from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TenantScopedMixin:
    """Every tenant-owned row carries tenant_id so queries can be isolated per tenant."""

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.tenant_id", ondelete="CASCADE"), index=True, nullable=False
    )
