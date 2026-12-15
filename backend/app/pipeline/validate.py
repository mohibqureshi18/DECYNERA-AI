"""Step 3, Data Validation: quality checks, rejected rows and a report for the uploader."""

from dataclasses import dataclass, field

import pandas as pd

from app.pipeline.standardize import DATE_COLUMNS, NUMERIC_COLUMNS, STANDARD_COLUMNS

REQUIRED_COLUMNS = ["order_date"]  # plus grand_total OR (price AND quantity)
MAX_REJECTED_SAMPLE = 25


class MissingColumnsError(ValueError):
    def __init__(self, missing: list[str], mapping: dict[str, str], unmapped: list[str]):
        self.missing = missing
        self.mapping = mapping
        self.unmapped = unmapped
        super().__init__("Required columns are missing: " + ", ".join(missing))


@dataclass
class ValidationResult:
    clean: pd.DataFrame
    report: dict = field(default_factory=dict)


def check_required_columns(mapping: dict[str, str], unmapped: list[str]) -> None:
    present = set(mapping.values())
    missing = [c for c in REQUIRED_COLUMNS if c not in present]
    if "grand_total" not in present and not {"price", "quantity"} <= present:
        missing.append("grand_total (or price and quantity)")
    if missing:
        raise MissingColumnsError(missing, mapping, unmapped)


def validate(df: pd.DataFrame, text: pd.DataFrame, mapping: dict[str, str], unmapped: list[str]) -> ValidationResult:
    check_required_columns(mapping, unmapped)
    df = df.copy()
    n = len(df)
    reasons: list[list[str]] = [[] for _ in range(n)]

    def flag(mask: pd.Series, reason: str) -> int:
        idx = mask.fillna(False).to_numpy().nonzero()[0]
        for i in idx:
            reasons[i].append(reason)
        return len(idx)

    present_cols = [c for c in STANDARD_COLUMNS if c in set(mapping.values())]
    missing_values = {c: int(text[c].isna().sum()) for c in present_cols if int(text[c].isna().sum())}

    invalid_values: dict[str, int] = {}
    for col in DATE_COLUMNS + NUMERIC_COLUMNS:
        if col not in present_cols:
            continue
        bad = text[col].notna() & df[col].isna()
        if bad.any():
            invalid_values[col] = int(bad.sum())

    # Fill grand_total from price x quantity where it is missing.
    derivable = df["grand_total"].isna() & df["price"].notna() & df["quantity"].notna()
    df.loc[derivable, "grand_total"] = df.loc[derivable, "price"] * df.loc[derivable, "quantity"]
    derived_totals = int(derivable.sum())

    flag(df["order_date"].isna() & text["order_date"].isna(), "missing order_date")
    flag(df["order_date"].isna() & text["order_date"].notna(), "invalid order_date")
    flag(df["grand_total"].isna(), "missing or invalid grand_total")
    for col in NUMERIC_COLUMNS:
        negatives = flag(df[col] < 0, f"negative {col}")
        if negatives:
            invalid_values[col] = invalid_values.get(col, 0) + negatives
    future = df["order_date"] > pd.Timestamp.now().normalize() + pd.Timedelta(days=1)
    if flag(future, "order_date in the future"):
        invalid_values["order_date"] = invalid_values.get("order_date", 0) + int(future.sum())

    dup_mask = df.duplicated(subset=STANDARD_COLUMNS, keep="first")
    duplicate_rows = flag(dup_mask, "duplicate row")

    rejected = pd.Series([bool(r) for r in reasons], index=df.index)
    clean = df[~rejected].copy()
    missing_customer = int(clean["customer_id"].isna().sum())

    sample = []
    for i in rejected.to_numpy().nonzero()[0][:MAX_REJECTED_SAMPLE]:
        sample.append({"row": int(i) + 2, "reasons": reasons[i]})  # +2 = header + 1-based rows

    warnings = []
    if "customer_id" not in present_cols:
        warnings.append("No customer ID column found, so customer features (RFM) cannot be computed.")
    elif missing_customer:
        warnings.append(f"{missing_customer} loaded rows have no customer ID and are left out of customer features.")
    if derived_totals:
        warnings.append(f"grand_total was calculated as price x quantity for {derived_totals} rows.")
    if unmapped:
        warnings.append(f"{len(unmapped)} columns were not recognised and were ignored.")

    reason_counts: dict[str, int] = {}
    for r in reasons:
        for reason in r:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1

    report = {
        "rows_received": n,
        "rows_loaded": int(len(clean)),
        "rows_rejected": int(rejected.sum()),
        "column_mapping": mapping,
        "unmapped_columns": unmapped,
        "missing_values": missing_values,
        "invalid_values": invalid_values,
        "duplicate_rows": duplicate_rows,
        "rejection_reasons": reason_counts,
        "rejected_sample": sample,
        "warnings": warnings,
    }
    if not clean.empty:
        report["date_range"] = {
            "from": clean["order_date"].min().date().isoformat(),
            "to": clean["order_date"].max().date().isoformat(),
        }
    return ValidationResult(clean=clean, report=report)
