import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_principal, require_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.database.session import get_db
from app.models import DataUpload
from app.schemas.data import PageMeta, UploadOut, UploadPage
from app.services.ingestion import create_upload
from app.worker import process_upload_task

router = APIRouter(prefix="/data", tags=["data"])


@router.post("/upload", response_model=UploadOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_data(
    file: UploadFile = File(..., description="CSV, XLSX or JSON order data"),
    principal: Principal = Depends(require_roles("owner", "manager", "api")),
    db: Session = Depends(get_db),
) -> DataUpload:
    """Accept a file and queue it for the processing pipeline (Celery worker).

    Returns 202 with status `processing`; poll GET /data/uploads/{upload_id} until it is
    `completed` or `failed`. With CELERY_EAGER=true the work runs inline and the response
    already carries the final status.
    """
    limit = get_settings().max_upload_mb * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise AppError(413, f"File is larger than {get_settings().max_upload_mb} MB")
    upload = create_upload(
        db,
        tenant_id=principal.tenant_id,
        user_id=principal.user_id,
        filename=file.filename or "upload",
        content=content,
    )
    process_upload_task.delay(str(upload.upload_id))
    db.refresh(upload)
    return upload


@router.get("/uploads", response_model=UploadPage)
def list_uploads(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> UploadPage:
    base = select(DataUpload).where(DataUpload.tenant_id == principal.tenant_id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    items = db.scalars(
        base.order_by(DataUpload.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return UploadPage(items=items, meta=PageMeta(page=page, page_size=page_size, total=total))


@router.get("/uploads/{upload_id}", response_model=UploadOut)
def get_upload(
    upload_id: uuid.UUID,
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> DataUpload:
    upload = db.scalar(
        select(DataUpload).where(DataUpload.upload_id == upload_id, DataUpload.tenant_id == principal.tenant_id)
    )
    if upload is None:
        raise AppError(404, "Upload not found")
    return upload
