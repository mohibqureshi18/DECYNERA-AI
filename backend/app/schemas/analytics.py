import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class DatasetRef(BaseModel):
    """The upload an analysis is based on. null in a response means all datasets combined."""

    upload_id: uuid.UUID
    filename: str
    rows_loaded: int
    created_at: datetime


class Period(BaseModel):
    date_from: date
    date_to: date
    days: int
    data_from: date
    data_to: date


class KpiValues(BaseModel):
    total_revenue: float
    total_orders: int
    active_customers: int
    avg_order_value: float
    items_sold: int
    cancellation_rate: float


class KpiChanges(BaseModel):
    total_revenue: float | None
    total_orders: float | None
    active_customers: float | None
    avg_order_value: float | None


class Insight(BaseModel):
    severity: Literal["good", "warning", "critical"]
    type: str
    message: str


class KpiResponse(BaseModel):
    is_simulated: bool
    dataset: DatasetRef | None = None
    currency: str = "PKR"
    period: Period
    kpis: KpiValues
    previous: KpiValues | None
    change_pct: KpiChanges
    insights: list[Insight]


class SeriesPoint(BaseModel):
    period: str
    revenue: float
    orders: int
    partial: bool = False


class CategoryRow(BaseModel):
    category: str
    revenue: float
    orders: int
    items: int
    revenue_share: float


class PaymentRow(BaseModel):
    payment_method: str
    orders: int


class StatusRow(BaseModel):
    order_status: str
    orders: int


class SalesResponse(BaseModel):
    is_simulated: bool
    dataset: DatasetRef | None = None
    currency: str = "PKR"
    period: Period
    granularity: Literal["day", "week", "month"]
    series: list[SeriesPoint]
    by_category: list[CategoryRow]
    by_payment_method: list[PaymentRow]
    by_order_status: list[StatusRow]


class CustomerOut(BaseModel):
    customer_id: str
    customer_since: date | None = None
    first_order_date: date | None = None
    last_order_date: date | None = None
    recency: int | None = None
    frequency: int | None = None
    monetary: float | None = None
    avg_order_value: float | None = None
    tenure_days: int | None = None
    total_items: int | None = None
    distinct_categories: int | None = None
    cancellation_rate: float | None = None
    r_score: int | None = None
    f_score: int | None = None
    m_score: int | None = None
    customer_segment: str | None = None
    churn_score: float | None = None
    risk_level: Literal["low", "medium", "high"] | None = None


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int


class CustomerPage(BaseModel):
    is_simulated: bool
    dataset: DatasetRef | None = None
    items: list[CustomerOut]
    meta: PageMeta


class SegmentRow(BaseModel):
    segment: str
    description: str
    customers: int
    customer_share: float
    revenue_share: float
    avg_recency: float
    avg_frequency: float
    avg_monetary: float




class ChurnSummary(BaseModel):
    scored_customers: int
    high_risk: int
    medium_risk: int
    low_risk: int
    distribution: list[dict]


class RfmAverages(BaseModel):
    recency: float
    frequency: float
    monetary: float


class RfmSummary(BaseModel):
    is_simulated: bool
    dataset: DatasetRef | None = None
    snapshot_date: date | None
    customers: int
    averages: RfmAverages | None
    segments: list[SegmentRow]
    churn: ChurnSummary | None
    churn_model_version: int | None = None


class TrainedOn(BaseModel):
    """scope "all": all datasets combined at training time. scope "upload": one dataset;
    deleted=true when that upload has since been deleted (filename is kept)."""

    scope: Literal["all", "upload"]
    upload_id: uuid.UUID | None = None
    filename: str | None = None
    deleted: bool = False


class ChurnModelOut(BaseModel):
    model_run_id: int
    version: int
    algorithm: str
    horizon_days: int | None
    cutoff_date: date | None
    n_customers: int
    churn_rate: float | None
    metrics: dict
    feature_importance: list | None
    created_at: str
    target_definition: str
    trained_on: TrainedOn
