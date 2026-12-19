from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Float, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TenantScopedMixin, TimestampMixin


class Customer(TenantScopedMixin, TimestampMixin, Base):
    """Customer profile with RFM values and churn score (Customer Intelligence module)."""

    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("tenant_id", "customer_id", name="uq_customers_tenant_ext"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_since: Mapped[date | None] = mapped_column(Date)
    recency: Mapped[int | None] = mapped_column(Integer)  # days since last purchase
    frequency: Mapped[int | None] = mapped_column(Integer)  # number of orders
    monetary: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))  # total spend
    # Extra features from feature extraction (Weeks 4-5), inputs for churn and segmentation.
    first_order_date: Mapped[date | None] = mapped_column(Date)
    last_order_date: Mapped[date | None] = mapped_column(Date)
    tenure_days: Mapped[int | None] = mapped_column(Integer)
    avg_order_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    total_items: Mapped[int | None] = mapped_column(Integer)
    distinct_categories: Mapped[int | None] = mapped_column(Integer)
    cancellation_rate: Mapped[float | None] = mapped_column(Float)
    r_score: Mapped[int | None] = mapped_column(Integer)  # 1..5, 5 = most recent
    f_score: Mapped[int | None] = mapped_column(Integer)
    m_score: Mapped[int | None] = mapped_column(Integer)
    churn_score: Mapped[float | None] = mapped_column(Float)  # 0..1, P(no purchase in 90 days)
    customer_segment: Mapped[str | None] = mapped_column(String(64))
