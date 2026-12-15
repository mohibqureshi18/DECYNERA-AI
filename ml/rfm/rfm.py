"""RFM calculation. Column names are parameters because the real schema is not confirmed yet."""

import pandas as pd


def compute_rfm(
    df: pd.DataFrame,
    customer_col: str = "customer_id",
    date_col: str = "order_date",
    invoice_col: str = "invoice_number",
    amount_col: str = "grand_total",
    snapshot_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    data = df.dropna(subset=[customer_col, date_col]).copy()
    data[date_col] = pd.to_datetime(data[date_col])
    snapshot = snapshot_date or data[date_col].max() + pd.Timedelta(days=1)
    rfm = data.groupby(customer_col).agg(
        recency=(date_col, lambda s: (snapshot - s.max()).days),
        frequency=(invoice_col, "nunique"),
        monetary=(amount_col, "sum"),
    )
    # Quintile scores 1..5 (5 = best). rank(method="first") avoids duplicate bin edges.
    rfm["r_score"] = pd.qcut(rfm["recency"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    return rfm.reset_index()
