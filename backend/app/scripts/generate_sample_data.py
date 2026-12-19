"""Generate a SYNTHETIC order file shaped like the Kaggle Pakistan e-commerce dataset.

It exists so the pipeline can be demoed and tested before the real dataset is inspected.
It is not real data. A few dirty rows (missing dates, negative prices, duplicates, bad
numbers) are added on purpose so the validation report has something to show.

Usage: python -m app.scripts.generate_sample_data [rows] [out.csv]
"""

import sys

import numpy as np
import pandas as pd

CATEGORIES = ["Mobiles & Tablets", "Men's Fashion", "Women's Fashion", "Appliances", "Beauty & Grooming",
              "Home & Living", "Superstore", "Computing", "Kids & Baby", "Health & Sports", "Books", "Others"]
PAYMENTS = ["cod", "Payaxis", "Easypay", "jazzwallet", "bankalfalah", "customercredit", "Easypay_MA", "apg"]
STATUSES = ["complete"] * 10 + ["canceled"] * 4 + ["order_refunded", "received", "closed", "pending", "cod"]


def generate(rows: int = 3000, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    customers = np.arange(1, max(rows // 6, 10) + 1)
    weights = rng.pareto(1.5, len(customers)) + 1
    weights /= weights.sum()
    cust = rng.choice(customers, size=rows, p=weights)
    since = {c: pd.Timestamp("2016-07-01") + pd.DateOffset(months=int(rng.integers(0, 24))) for c in customers}
    end = pd.Timestamp("2018-08-28")
    # Each customer is active for a random span after signing up (some stop buying early),
    # so the data has real churn behaviour. Dates never pass the end of the dataset.
    active_days = {c: int(rng.integers(30, 720)) for c in customers}
    dates = [
        since[c] + pd.Timedelta(days=int(rng.integers(0, max(1, min(active_days[c], (end - since[c]).days)))))
        for c in cust
    ]
    price = rng.choice([199, 499, 899, 1299, 2499, 5999, 15999, 34999], size=rows).astype(float)
    qty = rng.choice([1, 1, 1, 2, 3], size=rows)
    df = pd.DataFrame({
        "item_id": np.arange(211131, 211131 + rows),
        "status": rng.choice(STATUSES, size=rows),
        "created_at": [d.strftime("%-m/%-d/%Y") for d in dates],
        "sku": [f"SKU-{rng.integers(1000, 9999)}" for _ in range(rows)],
        "price": price,
        "qty_ordered": qty,
        "grand_total": (price * qty).round(2),
        "increment_id": [str(100147443 + i // 2) for i in range(rows)],  # ~2 lines per order
        "category_name_1": rng.choice(CATEGORIES, size=rows),
        "discount_amount": 0.0,
        "payment_method": rng.choice(PAYMENTS, size=rows),
        "Customer Since": [since[c].strftime("%Y-%-m") for c in cust],
        "Customer ID": cust.astype(float),  # the real file stores IDs as floats ("1.0")
    })
    # Keep each order on a single customer and date.
    first = df.groupby("increment_id")[["Customer ID", "created_at", "Customer Since"]].transform("first")
    df[["Customer ID", "created_at", "Customer Since"]] = first

    dirty = df.sample(n=max(rows // 100, 5), random_state=seed).index
    df.loc[dirty[0::5], "created_at"] = None
    df.loc[dirty[1::5], "price"] = -df.loc[dirty[1::5], "price"]
    df.loc[dirty[1::5], "grand_total"] = -df.loc[dirty[1::5], "grand_total"]
    df.loc[dirty[2::5], "grand_total"] = None  # derivable from price x qty
    df["grand_total"] = df["grand_total"].astype(object)
    df.loc[dirty[3::5], "grand_total"] = "abc"
    df.loc[dirty[4::5], "Customer ID"] = None
    df = pd.concat([df, df.sample(n=max(rows // 200, 3), random_state=1)], ignore_index=True)
    return df


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    out = sys.argv[2] if len(sys.argv) > 2 else "sample_data/synthetic_orders_sample.csv"
    generate(n).to_csv(out, index=False)
    print(f"Wrote {out}")
