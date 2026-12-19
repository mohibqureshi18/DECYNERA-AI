import uuid

from sqlalchemy import JSON, Enum, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TenantScopedMixin, TimestampMixin
from app.models.enums import UploadStatus


class DataUpload(TenantScopedMixin, TimestampMixin, Base):
    """One uploaded file and its validation report (Processing Pipeline, Layer 2)."""

    __tablename__ = "data_uploads"

    upload_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[UploadStatus] = mapped_column(
        Enum(UploadStatus, name="upload_status"), default=UploadStatus.processing, nullable=False
    )
    rows_received: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_loaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    customers_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    report: Mapped[dict | None] = mapped_column(JSON)
    error_message: Mapped[str | None] = mapped_column(String(1000))
    # SHA-256 of the file, to warn when the same file is uploaded twice.
    file_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
