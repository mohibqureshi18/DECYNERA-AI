import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import UploadStatus


class UploadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    upload_id: uuid.UUID
    filename: str
    file_type: str
    status: UploadStatus
    rows_received: int
    rows_loaded: int
    rows_rejected: int
    customers_updated: int
    error_message: str | None = None
    report: dict | None = None
    created_at: datetime


class UploadSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    upload_id: uuid.UUID
    filename: str
    file_type: str
    status: UploadStatus
    rows_received: int
    rows_loaded: int
    rows_rejected: int
    created_at: datetime


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int


class UploadPage(BaseModel):
    items: list[UploadSummary]
    meta: PageMeta


class DeleteResult(BaseModel):
    upload_id: uuid.UUID
    rows_deleted: int
    customers_remaining: int
