"""Loads a tenant's order rows for analytics, with a small cache and the MOCK_MODE fallback.

The cache key includes the tenant's latest completed upload, so new data is picked up
immediately. When a tenant has no data and MOCK_MODE is on, a synthetic dataset is used and
every response says is_simulated=true (spec section 16).
"""

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.intelligence.business import prepare
from app.models import DataUpload
from app.models.enums import UploadStatus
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


def tenant_orders(db: Session, tenant_id: int) -> TenantData:
    version = _version(db, tenant_id)
    if version[0] > 0:
        df = _cached(("tenant", tenant_id, version), lambda: _prep(load_tenant_records(db, tenant_id)))
        if not df.empty:
            return TenantData(df, False)
    if get_settings().mock_mode:
        return TenantData(_cached(("mock",), lambda: _prep(simulated_records())), True)
    return TenantData(pd.DataFrame(), False)


def _prep(df: pd.DataFrame) -> pd.DataFrame:
    return prepare(df) if not df.empty else df


def clear_cache() -> None:
    with _LOCK:
        _CACHE.clear()
