from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_principal, require_roles
from app.core.errors import AppError
from app.database.session import get_db
from app.intelligence import churn
from app.intelligence.customers import SEGMENTS, risk_level, rfm_summary, score_rfm
from app.models import BusinessRecord, Customer
from app.pipeline.features import customer_features
from app.schemas.analytics import ChurnModelOut, CustomerOut, CustomerPage, PageMeta, RfmSummary
from app.services.analytics_data import simulated_records
from app.services.customer_intelligence import active_model, load_customers, train_churn_model

router = APIRouter(prefix="/customers", tags=["customers"])

SORTS = {
    "churn_score": Customer.churn_score, "monetary": Customer.monetary,
    "recency": Customer.recency, "frequency": Customer.frequency,
}
SortName = Literal["churn_score", "-churn_score", "monetary", "-monetary", "recency", "-recency", "frequency", "-frequency"]

TARGET_DEFINITION = (
    "Churned = no valid (not cancelled or refunded) purchase in the {h} days after the cutoff date, "
    "for customers who bought at least once before it. Scores estimate the chance of no purchase "
    "in the next {h} days."
)


def _out(c) -> CustomerOut:
    data = CustomerOut.model_validate(c, from_attributes=True)
    data.risk_level = risk_level(data.churn_score)
    return data


@router.get("", response_model=CustomerPage)
def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    segment: str | None = Query(None, description="One of the RFM segment names"),
    min_churn_score: float | None = Query(None, ge=0, le=1),
    search: str | None = Query(None, max_length=64, description="Customer ID starts with"),
    sort: SortName = "-churn_score",
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> CustomerPage:
    """Customers with RFM values, segment and churn score. Use min_churn_score=0.7 and
    sort=-monetary for churn alerts (high-value customers at high risk)."""
    if segment and segment not in SEGMENTS:
        raise AppError(422, f"Unknown segment. Use one of: {', '.join(SEGMENTS)}")
    q = select(Customer).where(Customer.tenant_id == principal.tenant_id)
    if segment:
        q = q.where(Customer.customer_segment == segment)
    if min_churn_score is not None:
        q = q.where(Customer.churn_score >= min_churn_score)
    if search:
        q = q.where(Customer.customer_id.startswith(search, autoescape=True))
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    col = SORTS[sort.lstrip("-")]
    order = desc(col).nulls_last() if sort.startswith("-") else asc(col).nulls_last()
    rows = db.scalars(q.order_by(order, Customer.id).offset((page - 1) * page_size).limit(page_size)).all()
    return CustomerPage(is_simulated=False, items=[_out(c) for c in rows],
                        meta=PageMeta(page=page, page_size=page_size, total=total))


@router.get("/rfm", response_model=RfmSummary)
def rfm(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> RfmSummary:
    """RFM averages, segment distribution with revenue share, and churn-risk distribution."""
    df = load_customers(db, principal.tenant_id)
    if df.empty:
        from app.core.config import get_settings

        if not get_settings().mock_mode:
            raise AppError(404, "No customer data yet. Upload order data first.", code="no_data")
        recs = simulated_records()
        sim = score_rfm(customer_features(recs))
        sim["churn_score"] = float("nan")
        return RfmSummary(is_simulated=True, snapshot_date=pd.to_datetime(recs["order_date"]).max().date(),
                          **rfm_summary(sim))
    snapshot = db.scalar(select(func.max(BusinessRecord.order_date)).where(BusinessRecord.tenant_id == principal.tenant_id))
    run = active_model(db, principal.tenant_id)
    return RfmSummary(is_simulated=False, snapshot_date=snapshot,
                      churn_model_version=run.version if run else None, **rfm_summary(df))


def _model_out(run) -> ChurnModelOut:
    return ChurnModelOut(
        model_run_id=run.model_run_id, version=run.version, algorithm=run.algorithm,
        horizon_days=run.horizon_days, cutoff_date=run.cutoff_date, n_customers=run.n_customers,
        churn_rate=run.churn_rate, metrics=run.metrics, feature_importance=run.feature_importance,
        created_at=run.created_at.isoformat(),
        target_definition=TARGET_DEFINITION.format(h=run.horizon_days or churn.HORIZON_DAYS),
    )


@router.get("/churn/model", response_model=ChurnModelOut)
def churn_model(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> ChurnModelOut:
    run = active_model(db, principal.tenant_id)
    if run is None:
        raise AppError(404, "No churn model trained yet.", code="no_model")
    return _model_out(run)


@router.post("/churn/train", response_model=ChurnModelOut, status_code=201)
def train_churn(
    principal: Principal = Depends(require_roles("owner", "manager")),
    db: Session = Depends(get_db),
) -> ChurnModelOut:
    """Train and evaluate the churn model on this tenant's data, then score every customer.
    About 30 seconds for the full Kaggle dataset (115k customers)."""
    try:
        run = train_churn_model(db, principal.tenant_id, principal.user_id)
    except churn.InsufficientDataError as exc:
        raise AppError(422, str(exc), code="insufficient_data") from None
    return _model_out(run)


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: str, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> CustomerOut:
    c = db.scalar(select(Customer).where(Customer.tenant_id == principal.tenant_id, Customer.customer_id == customer_id))
    if c is None:
        raise AppError(404, "Customer not found")
    return _out(c)
