"""Layer 2 for one upload: store file -> (worker) extract -> standardize -> validate -> load
-> customer features -> RFM segments -> churn scores."""

import logging
import uuid
from pathlib import Path, PurePath

import pandas as pd
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import BusinessRecord, Customer, DataUpload
from app.models.enums import UploadStatus
from app.pipeline.extract import ExtractionError, extract
from app.pipeline.features import customer_features
from app.pipeline.standardize import STANDARD_COLUMNS, standardize
from app.pipeline.validate import MissingColumnsError, validate

log = logging.getLogger(__name__)
CHUNK = 5000


def create_upload(
    db: Session, *, tenant_id: int, user_id: int | None, filename: str, content: bytes
) -> DataUpload:
    """Store the file and an upload row with status `processing`. The worker does the rest."""
    upload = DataUpload(
        upload_id=uuid.uuid4(),
        tenant_id=tenant_id,
        uploaded_by=user_id,
        filename=filename[:255],
        file_type=PurePath(filename).suffix.lower().lstrip(".")[:16] or "unknown",
        status=UploadStatus.processing,
    )
    db.add(upload)
    path = _upload_path(upload.upload_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    db.commit()
    db.refresh(upload)
    return upload


def _upload_path(upload_id: uuid.UUID) -> Path:
    return Path(get_settings().upload_dir) / f"{upload_id}.bin"


def run_upload(db: Session, upload_id: uuid.UUID) -> DataUpload:
    """Worker entry point: process a stored file, then refresh customer intelligence."""
    upload = db.get(DataUpload, upload_id)
    if upload is None:
        raise ValueError(f"Upload {upload_id} not found")
    path = _upload_path(upload_id)
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return _fail(db, upload, "The uploaded file is no longer available. Upload it again.")
    try:
        return process_file(db, upload, content)
    except Exception as exc:  # noqa: BLE001  (never leave an upload stuck in "processing")
        log.exception("Upload %s failed", upload_id)
        db.rollback()
        upload = db.get(DataUpload, upload_id)
        return _fail(db, upload, f"Processing failed: {exc}")
    finally:
        path.unlink(missing_ok=True)


def process_file(db: Session, upload: DataUpload, content: bytes) -> DataUpload:
    try:
        raw, upload.file_type = extract(content, upload.filename)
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

    tenant_id = upload.tenant_id
    _load_records(db, tenant_id, upload.upload_id, result.clean)
    refresh_customer_features(db, tenant_id)

    from app.services.customer_intelligence import refresh_segments, score_churn

    refresh_segments(db, tenant_id)
    score_churn(db, tenant_id)

    upload.rows_loaded = result.report["rows_loaded"]
    upload.rows_rejected = result.report["rows_rejected"]
    upload.customers_updated = int(result.clean["customer_id"].nunique())  # customers in this file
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
        BusinessRecord.payment_method,
    ]
    # read_sql is ~3x faster than building rows through the ORM (1.3 s for 584k rows).
    df = pd.read_sql(select(*cols).where(BusinessRecord.tenant_id == tenant_id), db.connection())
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
