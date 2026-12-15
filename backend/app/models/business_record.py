import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TenantScopedMixin, TimestampMixin


class BusinessRecord(TenantScopedMixin, TimestampMixin, Base):
    """One order line from the e-commerce dataset (InvoiceNo, SKU, Category, ...)."""

    __tablename__ = "business_records"
    __table_args__ = (
        Index("ix_business_records_tenant_order_date", "tenant_id", "order_date"),
        Index("ix_business_records_tenant_customer", "tenant_id", "customer_id"),
    )

    record_id: Mapped[int] = mapped_column(primary_key=True)
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("data_uploads.upload_id", ondelete="SET NULL"), index=True
    )
    invoice_number: Mapped[str | None] = mapped_column(String(64))
    sku: Mapped[str | None] = mapped_column(String(128))
    # External customer id from the source data (not a FK, so raw uploads never fail).
    customer_id: Mapped[str | None] = mapped_column(String(64))
    order_date: Mapped[date | None] = mapped_column(Date)
    category: Mapped[str | None] = mapped_column(String(128))
    quantity: Mapped[int | None] = mapped_column(Integer)
    price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    grand_total: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    payment_method: Mapped[str | None] = mapped_column(String(64))
    order_status: Mapped[str | None] = mapped_column(String(64))
    customer_since: Mapped[date | None] = mapped_column(Date)
