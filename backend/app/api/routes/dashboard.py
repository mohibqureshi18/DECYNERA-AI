import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_principal
from app.core.errors import AppError
from app.database.session import get_db
from app.intelligence import business
from app.schemas.analytics import DatasetRef, KpiResponse, Period, SalesResponse
from app.services.analytics_data import TenantData, resolve_dataset, tenant_orders

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

PeriodName = Literal["30d", "90d", "12m", "all"]


DATASET_HELP = "One completed upload (GET /data/uploads). Leave out for all datasets combined."


def _data(db: Session, principal: Principal, upload_id: uuid.UUID | None) -> tuple[TenantData, DatasetRef | None]:
    upload = resolve_dataset(db, principal.tenant_id, upload_id)
    data = tenant_orders(db, principal.tenant_id, upload_id)
    if data.empty:
        msg = "This dataset has no valid order rows." if upload else "No business data yet. Upload order data first."
        raise AppError(404, msg, code="no_data")
    return data, (DatasetRef.model_validate(upload, from_attributes=True) if upload else None)


def _period(df, w: business.Window) -> Period:
    return Period(
        date_from=w.date_from.date(), date_to=w.date_to.date(), days=w.days,
        data_from=df["order_date"].min().date(), data_to=df["order_date"].max().date(),
    )


def _window(df, period, date_from, date_to) -> business.Window:
    if date_from and date_to and date_from > date_to:
        raise AppError(422, "date_from must be on or before date_to")
    return business.resolve_window(df, period, date_from, date_to)


@router.get("/kpis", response_model=KpiResponse)
def kpis(
    period: PeriodName = Query("90d", description="Ignored when date_from is given. Ends on the latest order date."),
    date_from: date | None = None,
    date_to: date | None = None,
    upload_id: uuid.UUID | None = Query(None, description=DATASET_HELP),
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> KpiResponse:
    """Module 1 headline KPIs, change against the previous period of equal length, and
    rule-based business risks."""
    data, dataset = _data(db, principal, upload_id)
    w = _window(data.frame, period, date_from, date_to)
    k = business.kpis(data.frame, w)
    return KpiResponse(
        is_simulated=data.is_simulated,
        dataset=dataset,
        period=_period(data.frame, w),
        kpis=k["current"],
        previous=k["previous"],
        change_pct=k["change_pct"],
        insights=business.insights(data.frame, w, k),
    )


@router.get("/sales", response_model=SalesResponse)
def sales(
    period: PeriodName = Query("12m"),
    date_from: date | None = None,
    date_to: date | None = None,
    granularity: Literal["day", "week", "month"] = "month",
    upload_id: uuid.UUID | None = Query(None, description=DATASET_HELP),
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> SalesResponse:
    """Revenue and orders over time, plus category, payment method and order status breakdowns."""
    data, dataset = _data(db, principal, upload_id)
    w = _window(data.frame, period, date_from, date_to)
    if granularity == "day" and w.days > 366:
        raise AppError(422, "Daily granularity is limited to one year; use week or month.")
    return SalesResponse(is_simulated=data.is_simulated, dataset=dataset, period=_period(data.frame, w),
                         **business.sales(data.frame, w, granularity))
