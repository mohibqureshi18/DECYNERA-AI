import uuid
from datetime import date

from sqlalchemy import JSON, Boolean, Date, Float, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TenantScopedMixin, TimestampMixin


class ModelRun(TenantScopedMixin, TimestampMixin, Base):
    """One trained ML model per row, with its evaluation. Supports the feedback loop
    (spec section 6: store predictions, evaluate, trigger manual retraining)."""

    __tablename__ = "model_runs"

    model_run_id: Mapped[int] = mapped_column(primary_key=True)
    model_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # "churn"
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    horizon_days: Mapped[int | None] = mapped_column(Integer)
    cutoff_date: Mapped[date | None] = mapped_column(Date)
    n_customers: Mapped[int] = mapped_column(Integer, nullable=False)
    churn_rate: Mapped[float | None] = mapped_column(Float)
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False)
    feature_importance: Mapped[list | None] = mapped_column(JSON)
    artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)
    trained_by: Mapped[int | None] = mapped_column(Integer)
    # Dataset the model was trained on: one upload, or None for all datasets combined.
    # dataset_name keeps the file name after the upload is deleted.
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("data_uploads.upload_id", ondelete="SET NULL")
    )
    dataset_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
