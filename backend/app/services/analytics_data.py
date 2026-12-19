"""Loads a tenant's order rows and customers for analytics, with a small cache and the
MOCK_MODE fallback.

Every analysis runs on a dataset scope: one completed upload (upload_id), or all of the
tenant's completed uploads combined (upload_id=None). The cache key includes the tenant's
completed uploads, so a new or deleted upload is picked up immediately. When a tenant has no
data and MOCK_MODE is on, a synthetic dataset is used and every response says
is_simulated=true (spec section 16).
"""

import uuid
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.intelligence import churn
from app.intelligence.business import prepare
from app.intelligence.customers import score_rfm
from app.models import Customer, DataUpload
from app.models.enums import UploadStatus
from app.pipeline.features import customer_features
from app.services.ingestion import load_tenant_records

_CACHE: "OrderedDict[tuple, pd.DataFrame]" = OrderedDict()
_LOCK = Lock()
_MAX = 8


@dataclass
class TenantData:
    frame: pd.DataFrame
    is_simulated: bool

    @property
    def empty(self) -> bool:
        return self.frame.empty


def _version(db: Session, tenant_id: int) -> tuple:
    row = db.execute(
        select(func.count(DataUpload.upload_id), func.max(DataUpload.created_at)).where(
            DataUpload.tenant_id == tenant_id, DataUpload.status == UploadStatus.completed
        )
    ).one()
    return (row[0], str(row[1]))


_KEY_LOCKS: dict[tuple, Lock] = {}


def _cached(key: tuple, build) -> pd.DataFrame:
    # One lock per key: when the dashboard fires several requests at once, only the first
    # loads the data and the others wait for it instead of loading it again.
    with _LOCK:
        key_lock = _KEY_LOCKS.setdefault(key, Lock())
    with key_lock:
        with _LOCK:
            if key in _CACHE:
                _CACHE.move_to_end(key)
                return _CACHE[key]
        df = build()
        with _LOCK:
            _CACHE[key] = df
            while len(_CACHE) > _MAX:
                old_key, _ = _CACHE.popitem(last=False)
                _KEY_LOCKS.pop(old_key, None)
    return df


def simulated_records() -> pd.DataFrame:
    from app.pipeline.standardize import standardize
    from app.pipeline.validate import validate
    from app.scripts.generate_sample_data import generate

    std, text, mapping, unmapped = standardize(generate(3000).astype("string"))
    return validate(std, text, mapping, unmapped).clean


def resolve_dataset(db: Session, tenant_id: int, upload_id: uuid.UUID | None) -> DataUpload | None:
    """The tenant's completed upload with this id, or None for "all datasets"."""
    if upload_id is None:
        return None
    upload = db.scalar(select(DataUpload).where(
        DataUpload.upload_id == upload_id, DataUpload.tenant_id == tenant_id))
    if upload is None or upload.status != UploadStatus.completed:
        raise AppError(404, "Dataset not found. Pick a completed upload, or leave upload_id out "
                            "for all datasets.", code="dataset_not_found")
    return upload


def tenant_orders(db: Session, tenant_id: int, upload_id: uuid.UUID | None = None) -> TenantData:
    version = _version(db, tenant_id)
    if version[0] > 0:
        df = _cached(("tenant", tenant_id, upload_id, version),
                     lambda: _prep(load_tenant_records(db, tenant_id, upload_id)))
        if not df.empty or upload_id is not None:
            return TenantData(df, False)
    if get_settings().mock_mode and upload_id is None:
        return TenantData(_cached(("mock",), lambda: _prep(simulated_records())), True)
    return TenantData(pd.DataFrame(), False)


CUSTOMER_COLUMNS = [
    "customer_id", "customer_since", "first_order_date", "last_order_date", "recency", "frequency",
    "monetary", "avg_order_value", "tenure_days", "total_items", "distinct_categories",
    "cancellation_rate", "r_score", "f_score", "m_score", "customer_segment", "churn_score",
]


def tenant_customers(db: Session, tenant_id: int, upload_id: uuid.UUID | None, model) -> pd.DataFrame:
    """One row per customer with RFM values, segment and churn score.

    All datasets: read from the customers table (kept up to date by every upload and delete).
    One dataset: computed from that upload's rows only, with recency measured from that
    dataset's latest order, then scored with the tenant's active churn model (`model` is
    (ModelRun, fitted pipeline) or None).
    """
    run_id = model[0].model_run_id if model else None
    key = ("customers", tenant_id, upload_id, _version(db, tenant_id), run_id)
    if upload_id is None:
        return _cached(key, lambda: _customers_from_table(db, tenant_id))
    return _cached(key, lambda: _customers_from_records(db, tenant_id, upload_id, model))


def _customers_from_table(db: Session, tenant_id: int) -> pd.DataFrame:
    cols = [getattr(Customer, c) for c in CUSTOMER_COLUMNS]
    df = pd.read_sql(select(*cols).where(Customer.tenant_id == tenant_id), db.connection())
    return _typed(df)


def _customers_from_records(db: Session, tenant_id: int, upload_id: uuid.UUID, model) -> pd.DataFrame:
    feats = customer_features(load_tenant_records(db, tenant_id, upload_id))
    if feats.empty:
        return pd.DataFrame(columns=CUSTOMER_COLUMNS)
    df = score_rfm(feats)
    df["churn_score"] = churn.predict(model[1], df).round(4) if model else float("nan")
    return _typed(df[CUSTOMER_COLUMNS])


def _typed(df: pd.DataFrame) -> pd.DataFrame:
    for c in ("monetary", "avg_order_value", "churn_score", "cancellation_rate"):
        df[c] = pd.to_numeric(df[c]).astype(float)
    return df


def _prep(df: pd.DataFrame) -> pd.DataFrame:
    return prepare(df) if not df.empty else df


def clear_cache() -> None:
    with _LOCK:
        _CACHE.clear()
