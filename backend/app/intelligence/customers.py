"""Module 2, Customer Intelligence: RFM scoring and segmentation.

Scores are quintiles from 1 to 5 (5 is best: most recent, most frequent, highest spend).
Segments follow the widely used RFM segment map on R and the average of F and M, so every
segment can be explained in one sentence.
"""

import numpy as np
import pandas as pd

SEGMENTS = {
    "Champions": "Bought recently, buy often and spend the most.",
    "Loyal": "Buy regularly and spend well.",
    "Potential Loyalist": "Recent customers with average frequency.",
    "New Customers": "Bought for the first time recently.",
    "Promising": "Recent buyers who have not spent much yet.",
    "Need Attention": "Above-average recency, frequency and spend, but slipping.",
    "About to Sleep": "Below-average recency and frequency.",
    "At Risk": "Spent well and bought often, but a long time ago.",
    "Cannot Lose Them": "Were among the best customers, now inactive.",
    "Hibernating": "Last purchase long ago, low spend and few orders.",
    "Lost": "Lowest recency, frequency and spend.",
}
SEGMENT_ORDER = list(SEGMENTS)


def _quintile(values: pd.Series, ascending: bool = True) -> pd.Series:
    """1..5 by rank. With fewer than 5 distinct ranks the scores are spread proportionally."""
    if values.empty:
        return pd.Series(dtype=int)
    ranks = values.rank(method="first", ascending=ascending)
    return np.ceil(ranks / len(values) * 5).clip(1, 5).astype(int)


def score_rfm(customers: pd.DataFrame) -> pd.DataFrame:
    """customers needs recency, frequency, monetary. Adds r_score, f_score, m_score,
    rfm_score ("545") and customer_segment."""
    df = customers.copy()
    buyers = df["frequency"].fillna(0) > 0
    df["r_score"] = 1
    df["f_score"] = 1
    df["m_score"] = 1
    if buyers.any():
        b = df[buyers]
        df.loc[buyers, "r_score"] = _quintile(b["recency"], ascending=False)  # lower recency = better
        df.loc[buyers, "f_score"] = _quintile(b["frequency"])
        df.loc[buyers, "m_score"] = _quintile(b["monetary"])
    df["rfm_score"] = df["r_score"].astype(str) + df["f_score"].astype(str) + df["m_score"].astype(str)
    df["customer_segment"] = [segment_for(r, f, m) for r, f, m in zip(df["r_score"], df["f_score"], df["m_score"])]
    df.loc[~buyers, "customer_segment"] = "Lost"
    return df


def segment_for(r: int, f: int, m: int) -> str:
    fm = (f + m) / 2
    if r >= 4 and fm >= 4:
        return "Champions"
    if r >= 3 and fm >= 3.5:
        return "Loyal"
    if r >= 4 and fm >= 2:
        return "Potential Loyalist" if f >= 2 else "New Customers"
    if r >= 4:
        return "New Customers" if f == 1 else "Promising"
    if r == 3 and fm >= 2.5:
        return "Need Attention"
    if r == 3:
        return "About to Sleep" if fm >= 1.5 else "Promising"
    if r <= 2 and fm >= 4.5:
        return "Cannot Lose Them"
    if r <= 2 and fm >= 3:
        return "At Risk"
    if r == 2 or fm >= 2:
        return "Hibernating"
    return "Lost"


def risk_level(score: float | None) -> str | None:
    if score is None or pd.isna(score):
        return None
    return "high" if score >= 0.7 else "medium" if score >= 0.4 else "low"


def rfm_summary(customers: pd.DataFrame) -> dict:
    """customers has recency, frequency, monetary, customer_segment, churn_score."""
    if customers.empty:
        return {"customers": 0, "averages": None, "segments": [], "churn": None}
    total_rev = float(customers["monetary"].sum()) or 1.0
    seg = customers.groupby("customer_segment").agg(
        customers=("customer_id", "count"),
        revenue=("monetary", "sum"),
        avg_recency=("recency", "mean"),
        avg_frequency=("frequency", "mean"),
        avg_monetary=("monetary", "mean"),
    )
    segments = []
    for name in SEGMENT_ORDER:
        if name not in seg.index:
            continue
        r = seg.loc[name]
        segments.append({
            "segment": name,
            "description": SEGMENTS[name],
            "customers": int(r.customers),
            "customer_share": round(int(r.customers) / len(customers), 4),
            "revenue_share": round(float(r.revenue) / total_rev, 4),
            "avg_recency": round(float(r.avg_recency), 1),
            "avg_frequency": round(float(r.avg_frequency), 2),
            "avg_monetary": round(float(r.avg_monetary), 2),
        })
    churn = None
    scored = customers["churn_score"].dropna() if "churn_score" in customers else pd.Series(dtype=float)
    if not scored.empty:
        bins = np.linspace(0, 1, 11)
        counts, _ = np.histogram(scored, bins=bins)
        churn = {
            "scored_customers": int(len(scored)),
            "high_risk": int((scored >= 0.7).sum()),
            "medium_risk": int(((scored >= 0.4) & (scored < 0.7)).sum()),
            "low_risk": int((scored < 0.4).sum()),
            "distribution": [
                {"from": round(float(bins[i]), 1), "to": round(float(bins[i + 1]), 1), "customers": int(c)}
                for i, c in enumerate(counts)
            ],
        }
    return {
        "customers": int(len(customers)),
        "averages": {
            "recency": round(float(customers["recency"].mean()), 1),
            "frequency": round(float(customers["frequency"].mean()), 2),
            "monetary": round(float(customers["monetary"].mean()), 2),
        },
        "segments": segments,
        "churn": churn,
    }
