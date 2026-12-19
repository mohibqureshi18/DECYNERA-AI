"""Module 1, Business Intelligence: KPIs, sales analysis, revenue trends, categories, risks.

Works on a DataFrame of order rows (columns as in business_records). Cancelled and refunded
orders are excluded from revenue and order counts, and reported as the cancellation rate.
"""

from dataclasses import dataclass

import pandas as pd

from app.pipeline.standardize import CANCELLED_STATUSES

PERIODS = {"30d": 30, "90d": 90, "12m": 365, "all": None}
GRANULARITY_FREQ = {"day": "D", "week": "W-MON", "month": "MS"}


@dataclass
class Window:
    date_from: pd.Timestamp
    date_to: pd.Timestamp

    @property
    def days(self) -> int:
        return (self.date_to - self.date_from).days + 1

    def previous(self) -> "Window":
        end = self.date_from - pd.Timedelta(days=1)
        return Window(end - pd.Timedelta(days=self.days - 1), end)


def _order_key(df: pd.DataFrame) -> pd.Series:
    inv = df["invoice_number"].astype("string")
    fallback = pd.Series("row-" + df.index.astype(str), index=df.index, dtype="string")
    return inv.where(inv.notna(), fallback)


def prepare(records: pd.DataFrame) -> pd.DataFrame:
    df = records.copy()
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["grand_total"] = pd.to_numeric(df["grand_total"]).astype(float)
    df["quantity"] = pd.to_numeric(df["quantity"]).fillna(0)
    df["order_key"] = _order_key(df)
    df["is_cancelled"] = df["order_status"].isin(CANCELLED_STATUSES)
    return df


def resolve_window(df: pd.DataFrame, period: str = "90d", date_from=None, date_to=None) -> Window:
    """Explicit dates win. Otherwise the window ends on the latest order date in the data
    (historical datasets end in the past) and spans the chosen period."""
    data_min, data_max = df["order_date"].min().normalize(), df["order_date"].max().normalize()
    end = pd.Timestamp(date_to) if date_to else data_max
    if date_from:
        start = pd.Timestamp(date_from)
    elif PERIODS.get(period) is None:
        start = data_min
    else:
        start = end - pd.Timedelta(days=PERIODS[period] - 1)
    return Window(start, end)


def _slice(df: pd.DataFrame, w: Window) -> pd.DataFrame:
    return df[(df["order_date"] >= w.date_from) & (df["order_date"] <= w.date_to)]


def _metrics(df: pd.DataFrame) -> dict:
    valid = df[~df["is_cancelled"]]
    orders_all = df["order_key"].nunique()
    orders = valid["order_key"].nunique()
    revenue = float(valid["grand_total"].sum())
    cancelled_orders = df.loc[df["is_cancelled"], "order_key"].nunique()
    return {
        "total_revenue": round(revenue, 2),
        "total_orders": int(orders),
        "active_customers": int(valid["customer_id"].nunique()),
        "avg_order_value": round(revenue / orders, 2) if orders else 0.0,
        "items_sold": int(valid["quantity"].sum()),
        "cancellation_rate": round(cancelled_orders / orders_all, 4) if orders_all else 0.0,
    }


def _pct_change(cur: float, prev: float) -> float | None:
    if not prev:
        return None
    return round((cur - prev) / prev * 100, 2)


def kpis(df: pd.DataFrame, w: Window) -> dict:
    cur = _metrics(_slice(df, w))
    prev_window = w.previous()
    has_prev = df["order_date"].min() <= prev_window.date_to
    prev = _metrics(_slice(df, prev_window)) if has_prev else None
    changes = {}
    for key in ("total_revenue", "total_orders", "active_customers", "avg_order_value"):
        changes[key] = _pct_change(cur[key], prev[key]) if prev else None
    return {"current": cur, "previous": prev, "change_pct": changes}


def sales(df: pd.DataFrame, w: Window, granularity: str = "month") -> dict:
    part = _slice(df, w)
    valid = part[~part["is_cancelled"]]
    freq = GRANULARITY_FREQ[granularity]
    # Buckets are labelled by their first day (weeks start on Monday).
    g = valid.set_index("order_date").groupby(pd.Grouper(freq=freq, label="left", closed="left"))
    series = pd.DataFrame({"revenue": g["grand_total"].sum(), "orders": g["order_key"].nunique()})
    # Show every period in the window, including empty ones.
    first = {
        "D": w.date_from,
        "W-MON": w.date_from - pd.Timedelta(days=w.date_from.weekday()),
        "MS": w.date_from.to_period("M").start_time,
    }[freq]
    full = pd.date_range(first, w.date_to, freq=freq)
    series = series.reindex(full.union(series.index), fill_value=0)
    fmt = "%Y-%m" if granularity == "month" else "%Y-%m-%d"
    offset = {"day": pd.offsets.Day(1), "week": pd.offsets.Week(1), "month": pd.offsets.MonthBegin(1)}[granularity]
    series_out = [
        {
            "period": idx.strftime(fmt),
            "revenue": round(float(r.revenue), 2),
            "orders": int(r.orders),
            # The window cuts this bucket short, so it is not comparable with full ones.
            "partial": bool(idx < w.date_from or idx + offset - pd.Timedelta(days=1) > w.date_to),
        }
        for idx, r in series.iterrows()
    ]

    total_rev = float(valid["grand_total"].sum()) or 1.0
    cat = valid.groupby(valid["category"].fillna("Unknown")).agg(
        revenue=("grand_total", "sum"), orders=("order_key", "nunique"), items=("quantity", "sum")
    ).sort_values("revenue", ascending=False)
    by_category = [
        {"category": k, "revenue": round(float(r.revenue), 2), "orders": int(r.orders),
         "items": int(r["items"]), "revenue_share": round(float(r.revenue) / total_rev, 4)}
        for k, r in cat.iterrows()
    ]
    pay = valid.groupby(valid["payment_method"].fillna("unknown"))["order_key"].nunique().sort_values(ascending=False)
    status = part.groupby(part["order_status"].fillna("unknown"))["order_key"].nunique().sort_values(ascending=False)
    return {
        "granularity": granularity,
        "series": series_out,
        "by_category": by_category,
        "by_payment_method": [{"payment_method": k, "orders": int(v)} for k, v in pay.items()],
        "by_order_status": [{"order_status": k, "orders": int(v)} for k, v in status.items()],
    }


def insights(df: pd.DataFrame, w: Window, k: dict) -> list[dict]:
    """Rule-based business risks and highlights. Every item states the numbers behind it."""
    out: list[dict] = []
    ch = k["change_pct"]
    cur = k["current"]
    if ch["total_revenue"] is not None:
        if ch["total_revenue"] <= -10:
            out.append({"severity": "critical" if ch["total_revenue"] <= -25 else "warning", "type": "revenue_drop",
                        "message": f"Revenue fell {abs(ch['total_revenue']):.1f}% compared with the previous {w.days} days."})
        elif ch["total_revenue"] >= 10:
            out.append({"severity": "good", "type": "revenue_growth",
                        "message": f"Revenue grew {ch['total_revenue']:.1f}% compared with the previous {w.days} days."})
    if cur["cancellation_rate"] >= 0.2:
        out.append({"severity": "critical" if cur["cancellation_rate"] >= 0.35 else "warning", "type": "high_cancellations",
                    "message": f"{cur['cancellation_rate'] * 100:.1f}% of orders were cancelled or refunded."})
    if ch["active_customers"] is not None and ch["active_customers"] <= -10:
        out.append({"severity": "warning", "type": "customer_decline",
                    "message": f"Active customers fell {abs(ch['active_customers']):.1f}% compared with the previous period."})

    # Category with the biggest revenue decline (at least 5% of previous revenue).
    prev = w.previous()
    if df["order_date"].min() <= prev.date_to:
        def cat_rev(x):
            v = x[~x["is_cancelled"]]
            return v.groupby(v["category"].fillna("Unknown"))["grand_total"].sum()
        a, b = cat_rev(_slice(df, w)), cat_rev(_slice(df, prev))
        joined = pd.concat([a.rename("cur"), b.rename("prev")], axis=1).fillna(0)
        joined = joined[joined["prev"] >= 0.05 * joined["prev"].sum()]
        if not joined.empty:
            joined["chg"] = (joined["cur"] - joined["prev"]) / joined["prev"] * 100
            worst = joined["chg"].idxmin()
            if joined.loc[worst, "chg"] <= -15:
                out.append({"severity": "warning", "type": "category_decline",
                            "message": f"{worst} revenue fell {abs(joined.loc[worst, 'chg']):.1f}% from the previous period."})
    return out
