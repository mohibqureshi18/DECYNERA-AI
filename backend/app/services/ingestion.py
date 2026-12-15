"""Orchestrates Layer 2 for one upload: extract -> standardize -> validate -> load -> features."""

import logging
import uuid

import pandas as pd
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.models import BusinessRecord, Customer, DataUpload
from app.models.enums import UploadStatus
from app.pipeline.extract import ExtractionError, extract
from app.pipeline.features import customer_features
from app.pipeline.standardize import STANDARD_COLUMNS, standardize
from app.pipeline.validate import MissingColumnsError, validate

log = logging.getLogger(__name__)
CHUNK = 5000


def process_upload(
    db: Session, *, tenant_id: int, user_id: int | None, filename: str, content: bytes
) -> DataUpload:
    upload = DataUpload(
        upload_id=uuid.uuid4(),
        tenant_id=tenant_id,
        uploaded_by=user_id,
        filename=filename[:255],
        file_type="unknown",
        status=UploadStatus.processing,
    )
    db.add(upload)
    db.flush()

    try:
        raw, upload.file_type = extract(content, filename)
        upload.rows_received = len(raw)
        std, text, mapping, unmapped = standardize(raw)
        result = validate(std, text, mapping, unmapped)
    except MissingColumnsError as exc:
        return _fail(db, upload, str(exc), {
            "missing_required_columns": exc.missing,
            "column_mapping": exc.mapping,
            "unmapped_columns": exc.unmapped,
        })
    except ExtractionError as exc:
        return _fail(db, upload, str(exc))

    _load_records(db, tenant_id, upload.upload_id, result.clean)
    refresh_customer_features(db, tenant_id)
    customers = int(result.clean["customer_id"].nunique())

    upload.rows_loaded = result.report["rows_loaded"]
    upload.rows_rejected = result.report["rows_rejected"]
    upload.customers_updated = customers  # customers that appear in this file
    upload.report = result.report
    upload.status = UploadStatus.completed
    db.commit()
    db.refresh(upload)
    log.info("Upload %s: %s loaded, %s rejected", upload.upload_id, upload.rows_loaded, upload.rows_rejected)
    return upload


def _fail(db: Session, upload: DataUpload, message: str, report: dict | None = None) -> DataUpload:
    upload.status = UploadStatus.failed
    upload.error_message = message[:1000]
    upload.report = report
    db.commit()
    db.refresh(upload)
    return upload


def _to_python(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.date()
    if hasattr(v, "item"):  # numpy scalar
        return v.item()
    return v


def _load_records(db: Session, tenant_id: int, upload_id: uuid.UUID, clean: pd.DataFrame) -> None:
    clean = clean.copy()
    clean["quantity"] = clean["quantity"].round()
    rows = [
        {"tenant_id": tenant_id, "upload_id": upload_id, **{c: _to_python(r[c]) for c in STANDARD_COLUMNS}}
        for r in clean.to_dict("records")
    ]
    for row in rows:
        if row["quantity"] is not None:
            row["quantity"] = int(row["quantity"])
    for i in range(0, len(rows), CHUNK):
        db.execute(insert(BusinessRecord), rows[i : i + CHUNK])


def load_tenant_records(db: Session, tenant_id: int) -> pd.DataFrame:
    cols = [
        BusinessRecord.customer_id,
        BusinessRecord.invoice_number,
        BusinessRecord.order_date,
        BusinessRecord.grand_total,
        BusinessRecord.quantity,
        BusinessRecord.category,
        BusinessRecord.order_status,
        BusinessRecord.customer_since,
    ]
    result = db.execute(select(*cols).where(BusinessRecord.tenant_id == tenant_id))
    df = pd.DataFrame(result.all(), columns=[c.key for c in cols])
    if not df.empty:
        df["grand_total"] = pd.to_numeric(df["grand_total"]).astype(float)
        df["quantity"] = pd.to_numeric(df["quantity"])
    return df


def refresh_customer_features(db: Session, tenant_id: int) -> int:
    """Recompute features for all of the tenant's customers. Keeps churn_score and segment."""
    records = load_tenant_records(db, tenant_id)
    if records.empty:
        return 0
    feats = customer_features(records)
    existing = {
        c.customer_id: c
        for c in db.scalars(select(Customer).where(Customer.tenant_id == tenant_id))
    }
    seen = set()
    for row in feats.to_dict("records"):
        values = {k: _to_python(v) for k, v in row.items()}
        cid = values.pop("customer_id")
        seen.add(cid)
        customer = existing.get(cid)
        if customer is None:
            db.add(Customer(tenant_id=tenant_id, customer_id=cid, **values))
        else:
            for k, v in values.items():
                setattr(customer, k, v)
    stale = set(existing) - seen
    if stale:
        db.execute(delete(Customer).where(Customer.tenant_id == tenant_id, Customer.customer_id.in_(stale)))
    db.flush()
    return len(feats)
