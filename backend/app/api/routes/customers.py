import uuid
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_principal, require_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.database.session import get_db
from app.intelligence import churn
from app.intelligence.customers import SEGMENTS, risk_level, rfm_summary, score_rfm
from app.models import BusinessRecord, DataUpload
from app.pipeline.features import customer_features
from app.schemas.analytics import (
    ChurnModelOut, CustomerOut, CustomerPage, DatasetRef, PageMeta, RfmSummary, TrainedOn,
)
from app.services.analytics_data import resolve_dataset, simulated_records, tenant_customers
from app.services.customer_intelligence import active_model, loaded_model, train_churn_model

router = APIRouter(prefix="/customers", tags=["customers"])

SortName = Literal["churn_score", "-churn_score", "monetary", "-monetary", "recency", "-recency", "frequency", "-frequency"]
DATASET_HELP = "One completed upload (GET /data/uploads). Leave out for all datasets combined."

TARGET_DEFINITION = (
    "Churned = no valid (not cancelled or refunded) purchase in the {h} days after the cutoff date, "
    "for customers who bought at least once before it. Scores estimate the chance of no purchase "
    "in the next {h} days."
)


def _scope(db: Session, principal: Principal, upload_id: uuid.UUID | None):
    upload = resolve_dataset(db, principal.tenant_id, upload_id)
    df = tenant_customers(db, principal.tenant_id, upload_id, loaded_model(db, principal.tenant_id))
    ref = DatasetRef.model_validate(upload, from_attributes=True) if upload else None
    return df, ref


def _clean(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.date()
    return v.item() if hasattr(v, "item") else v


def _out(row: dict) -> CustomerOut:
    data = CustomerOut(**{k: _clean(v) for k, v in row.items()})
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
    upload_id: uuid.UUID | None = Query(None, description=DATASET_HELP),
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> CustomerPage:
    """Customers with RFM values, segment and churn score. Use min_churn_score=0.7 and
    sort=-monetary for churn alerts (high-value customers at high risk)."""
    if segment and segment not in SEGMENTS:
        raise AppError(422, f"Unknown segment. Use one of: {', '.join(SEGMENTS)}")
    df, ref = _scope(db, principal, upload_id)
    if segment:
        df = df[df["customer_segment"] == segment]
    if min_churn_score is not None:
        df = df[df["churn_score"] >= min_churn_score]
    if search:
        df = df[df["customer_id"].astype(str).str.startswith(search)]
    col = sort.lstrip("-")
    df = df.sort_values([col, "customer_id"], ascending=[not sort.startswith("-"), True], na_position="last")
    rows = df.iloc[(page - 1) * page_size: page * page_size].to_dict("records")
    return CustomerPage(is_simulated=False, dataset=ref, items=[_out(r) for r in rows],
                        meta=PageMeta(page=page, page_size=page_size, total=len(df)))


@router.get("/rfm", response_model=RfmSummary)
def rfm(
    upload_id: uuid.UUID | None = Query(None, description=DATASET_HELP),
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> RfmSummary:
    """RFM averages, segment distribution with revenue share, and churn-risk distribution."""
    df, ref = _scope(db, principal, upload_id)
    if df.empty:
        if ref is not None or not get_settings().mock_mode:
            raise AppError(404, "No customer data yet. Upload order data first.", code="no_data")
        recs = simulated_records()
        sim = score_rfm(customer_features(recs))
        sim["churn_score"] = float("nan")
        return RfmSummary(is_simulated=True, snapshot_date=pd.to_datetime(recs["order_date"]).max().date(),
                          **rfm_summary(sim))
    q = select(func.max(BusinessRecord.order_date)).where(BusinessRecord.tenant_id == principal.tenant_id)
    if upload_id is not None:
        q = q.where(BusinessRecord.upload_id == upload_id)
    run = active_model(db, principal.tenant_id)
    return RfmSummary(is_simulated=False, dataset=ref, snapshot_date=db.scalar(q),
                      churn_model_version=run.version if run else None, **rfm_summary(df))


def _model_out(db: Session, run) -> ChurnModelOut:
    if run.upload_id is None and run.dataset_name is None:
        trained_on = TrainedOn(scope="all")
    else:
        exists = run.upload_id is not None and db.get(DataUpload, run.upload_id) is not None
        trained_on = TrainedOn(scope="upload", upload_id=run.upload_id, filename=run.dataset_name, deleted=not exists)
    return ChurnModelOut(
        model_run_id=run.model_run_id, version=run.version, algorithm=run.algorithm,
        horizon_days=run.horizon_days, cutoff_date=run.cutoff_date, n_customers=run.n_customers,
        churn_rate=run.churn_rate, metrics=run.metrics, feature_importance=run.feature_importance,
        created_at=run.created_at.isoformat(),
        target_definition=TARGET_DEFINITION.format(h=run.horizon_days or churn.HORIZON_DAYS),
        trained_on=trained_on,
    )


@router.get("/churn/model", response_model=ChurnModelOut)
def churn_model(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> ChurnModelOut:
    """The tenant's active churn model. It scores customers in every dataset view."""
    run = active_model(db, principal.tenant_id)
    if run is None:
        raise AppError(404, "No churn model trained yet.", code="no_model")
    return _model_out(db, run)


@router.post("/churn/train", response_model=ChurnModelOut, status_code=201)
def train_churn(
    upload_id: uuid.UUID | None = Query(None, description="Train on one dataset. Leave out to train on all datasets combined."),
    principal: Principal = Depends(require_roles("owner", "manager")),
    db: Session = Depends(get_db),
) -> ChurnModelOut:
    """Train and evaluate the churn model on one dataset or all of them, make it the active
    model, then score every customer. About 30 seconds for the full Kaggle dataset."""
    upload = resolve_dataset(db, principal.tenant_id, upload_id)
    try:
        run = train_churn_model(db, principal.tenant_id, principal.user_id, upload)
    except churn.InsufficientDataError as exc:
        raise AppError(422, str(exc), code="insufficient_data") from None
    return _model_out(db, run)


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: str,
    upload_id: uuid.UUID | None = Query(None, description=DATASET_HELP),
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> CustomerOut:
    df, _ = _scope(db, principal, upload_id)
    match = df[df["customer_id"] == customer_id]
    if match.empty:
        raise AppError(404, "Customer not found")
    return _out(match.iloc[0].to_dict())
