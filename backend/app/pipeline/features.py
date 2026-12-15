"""Feature extraction (Weeks 4-5): per-customer RFM features and tenant-level trends.

Recency is measured against the latest order date in the tenant's data plus one day, not
today, because the dataset is historical. Cancelled and refunded orders count toward the
cancellation rate but not toward frequency or monetary value.
"""

import pandas as pd

from app.pipeline.standardize import CANCELLED_STATUSES

CUSTOMER_FEATURE_COLUMNS = [
    "customer_id",
    "customer_since",
    "first_order_date",
    "last_order_date",
    "recency",
    "frequency",
    "monetary",
    "avg_order_value",
    "total_items",
    "distinct_categories",
    "cancellation_rate",
    "tenure_days",
]


def _order_key(df: pd.DataFrame) -> pd.Series:
    """Invoice number, or a per-row key when it is missing (each such row is its own order)."""
    inv = df["invoice_number"].astype("string")
    fallback = pd.Series("row-" + df.index.astype(str), index=df.index, dtype="string")
    return inv.where(inv.notna(), fallback)


def snapshot_date(records: pd.DataFrame) -> pd.Timestamp:
    return pd.to_datetime(records["order_date"]).max().normalize() + pd.Timedelta(days=1)


def customer_features(records: pd.DataFrame, snapshot: pd.Timestamp | None = None) -> pd.DataFrame:
    """records needs: customer_id, invoice_number, order_date, grand_total, quantity,
    category, order_status, customer_since. Returns one row per customer."""
    df = records.dropna(subset=["customer_id", "order_date"]).copy()
    if df.empty:
        return pd.DataFrame(columns=CUSTOMER_FEATURE_COLUMNS)
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["customer_since"] = pd.to_datetime(df["customer_since"])
    snap = snapshot if snapshot is not None else snapshot_date(df)
    # Rows without an invoice number count as their own order.
    df["order_key"] = _order_key(df)
    df["is_cancelled"] = df["order_status"].isin(CANCELLED_STATUSES)

    all_orders = df.groupby("customer_id").agg(
        first_order_date=("order_date", "min"),
        customer_since=("customer_since", "min"),
        orders_all=("order_key", "nunique"),
    )
    cancelled_orders = df[df["is_cancelled"]].groupby("customer_id")["order_key"].nunique()

    valid = df[~df["is_cancelled"]]
    agg = valid.groupby("customer_id").agg(
        last_order_date=("order_date", "max"),
        frequency=("order_key", "nunique"),
        monetary=("grand_total", "sum"),
        total_items=("quantity", "sum"),
        distinct_categories=("category", "nunique"),
    )
    out = all_orders.join(agg, how="left")
    out["cancellation_rate"] = (cancelled_orders.reindex(out.index).fillna(0) / out["orders_all"]).round(4)
    # Customers with only cancelled orders: no valid purchase yet.
    out["frequency"] = out["frequency"].fillna(0).astype(int)
    out["monetary"] = out["monetary"].fillna(0.0).round(2)
    out["total_items"] = out["total_items"].fillna(0).astype(int)
    out["distinct_categories"] = out["distinct_categories"].fillna(0).astype(int)
    last = out["last_order_date"].fillna(out["first_order_date"])
    out["recency"] = (snap - last).dt.days.astype(int)
    out["avg_order_value"] = (out["monetary"] / out["frequency"].where(out["frequency"] > 0)).round(2)
    since = out["customer_since"].fillna(out["first_order_date"])
    out["tenure_days"] = (snap - since).dt.days.clip(lower=0).astype(int)
    for col in ("first_order_date", "last_order_date", "customer_since"):
        out[col] = out[col].dt.date
    return out.reset_index()[CUSTOMER_FEATURE_COLUMNS]


def revenue_trend(records: pd.DataFrame, freq: str = "MS") -> pd.DataFrame:
    """Revenue and order count per period (default monthly), excluding cancelled orders."""
    df = records[~records["order_status"].isin(CANCELLED_STATUSES)].copy()
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["order_key"] = _order_key(df)
    g = df.set_index("order_date").groupby(pd.Grouper(freq=freq))
    out = pd.DataFrame({"revenue": g["grand_total"].sum().round(2), "orders": g["order_key"].nunique()})
    out["revenue_growth_pct"] = (out["revenue"].pct_change() * 100).round(2)
    return out.reset_index().rename(columns={"order_date": "period"})


def category_breakdown(records: pd.DataFrame) -> pd.DataFrame:
    df = records[~records["order_status"].isin(CANCELLED_STATUSES)]
    out = df.groupby("category", dropna=False).agg(revenue=("grand_total", "sum"), items=("quantity", "sum"))
    out["revenue_share"] = (out["revenue"] / out["revenue"].sum()).round(4)
    return out.sort_values("revenue", ascending=False).reset_index()
