"""Module 2 services: RFM segmentation, churn training and scoring, all tenant-scoped."""

import logging
from pathlib import Path

import joblib
import pandas as pd
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.intelligence import churn
from app.intelligence.customers import score_rfm
from app.models import Customer, DataUpload, ModelRun
from app.services.ingestion import load_tenant_records

log = logging.getLogger(__name__)

CUSTOMER_COLS = ["customer_id", *churn.FEATURES, "customer_segment", "churn_score"]


def load_customers(db: Session, tenant_id: int) -> pd.DataFrame:
    cols = [getattr(Customer, c) for c in CUSTOMER_COLS]
    rows = db.execute(select(*cols).where(Customer.tenant_id == tenant_id)).all()
    df = pd.DataFrame(rows, columns=CUSTOMER_COLS)
    for c in ("monetary", "avg_order_value"):
        df[c] = pd.to_numeric(df[c]).astype(float)
    df["churn_score"] = pd.to_numeric(df["churn_score"]).astype(float)
    return df


def refresh_segments(db: Session, tenant_id: int) -> int:
    df = load_customers(db, tenant_id)
    if df.empty:
        return 0
    scored = score_rfm(df)
    _bulk_update(db, tenant_id, scored[["customer_id", "r_score", "f_score", "m_score", "customer_segment"]])
    return len(scored)


def _bulk_update(db: Session, tenant_id: int, values: pd.DataFrame) -> None:
    ids = dict(db.execute(select(Customer.customer_id, Customer.id).where(Customer.tenant_id == tenant_id)).all())
    rows = []
    for rec in values.to_dict("records"):
        cid = rec.pop("customer_id")
        if cid in ids:
            rows.append({"id": ids[cid], **{k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in rec.items()}})
    if rows:
        db.execute(update(Customer), rows)


def active_model(db: Session, tenant_id: int, model_type: str = "churn") -> ModelRun | None:
    return db.scalar(
        select(ModelRun)
        .where(ModelRun.tenant_id == tenant_id, ModelRun.model_type == model_type, ModelRun.is_active.is_(True))
        .order_by(ModelRun.version.desc())
    )


_PIPELINES: dict[int, object] = {}


def loaded_model(db: Session, tenant_id: int):
    """(active ModelRun, fitted pipeline), or None when no usable model exists."""
    run = active_model(db, tenant_id)
    if run is None or not Path(run.artifact_path).exists():
        return None
    if run.model_run_id not in _PIPELINES:
        _PIPELINES.clear()  # keep only the latest model in memory
        _PIPELINES[run.model_run_id] = joblib.load(run.artifact_path)
    return run, _PIPELINES[run.model_run_id]


def score_churn(db: Session, tenant_id: int) -> int:
    run = active_model(db, tenant_id)
    if run is None or not Path(run.artifact_path).exists():
        return 0
    model = joblib.load(run.artifact_path)
    df = load_customers(db, tenant_id)
    if df.empty:
        return 0
    df["churn_score"] = churn.predict(model, df).round(4)
    _bulk_update(db, tenant_id, df[["customer_id", "churn_score"]])
    return len(df)


def train_churn_model(db: Session, tenant_id: int, user_id: int | None, dataset: DataUpload | None = None) -> ModelRun:
    """Train on one dataset (upload) or, when dataset is None, on all datasets combined.
    The new model becomes the tenant's active model and scores every customer."""
    records = load_tenant_records(db, tenant_id, dataset.upload_id if dataset else None)
    if records.empty:
        raise churn.InsufficientDataError("Upload order data before training the churn model.")
    result = churn.train(records)

    version = (db.scalar(select(func.max(ModelRun.version)).where(
        ModelRun.tenant_id == tenant_id, ModelRun.model_type == "churn")) or 0) + 1
    path = Path(get_settings().model_dir) / f"tenant_{tenant_id}" / f"churn_v{version}.joblib"
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(result.model, path)

    db.execute(update(ModelRun).where(ModelRun.tenant_id == tenant_id, ModelRun.model_type == "churn").values(is_active=False))
    run = ModelRun(
        tenant_id=tenant_id,
        model_type="churn",
        algorithm=result.algorithm,
        version=version,
        horizon_days=result.horizon_days,
        cutoff_date=result.cutoff_date.date(),
        n_customers=result.n_customers,
        churn_rate=result.churn_rate,
        metrics=result.metrics,
        feature_importance=result.feature_importance,
        artifact_path=str(path),
        trained_by=user_id,
        upload_id=dataset.upload_id if dataset else None,
        dataset_name=dataset.filename if dataset else None,
        is_active=True,
    )
    db.add(run)
    db.flush()
    score_churn(db, tenant_id)
    db.commit()
    db.refresh(run)
    log.info("Tenant %s churn model v%s (%s) F1=%s", tenant_id, version, result.algorithm,
             result.metrics["models"][result.algorithm]["f1"])
    return run


def refresh_customer_intelligence(db: Session, tenant_id: int) -> dict:
    segmented = refresh_segments(db, tenant_id)
    scored = score_churn(db, tenant_id)
    db.commit()
    return {"segmented": segmented, "churn_scored": scored}
