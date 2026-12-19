"""Step 4, Data Standardization: map source columns to standard names and normalize values.

The aliases cover the column names in the project spec (InvoiceNo, Grand Total, ...) and the
names used in the Kaggle "Pakistan's Largest E-Commerce Dataset" (increment_id, qty_ordered,
category_name_1, created_at, status, ...). Add new aliases here when a new source appears.
"""

import re

import pandas as pd

STANDARD_COLUMNS = [
    "invoice_number",
    "sku",
    "customer_id",
    "order_date",
    "category",
    "quantity",
    "price",
    "grand_total",
    "payment_method",
    "order_status",
    "customer_since",
]

ALIASES: dict[str, list[str]] = {
    "invoice_number": ["invoice_number", "invoiceno", "invoice_no", "invoice", "increment_id", "order_id", "order_number"],
    "sku": ["sku", "product_id", "item_sku", "stockcode"],
    "customer_id": ["customer_id", "customerid", "customer", "client_id"],
    "order_date": ["order_date", "orderdate", "created_at", "invoice_date", "invoicedate", "date", "working_date"],
    "category": ["category", "category_name_1", "category_name", "product_category"],
    "quantity": ["quantity", "qty_ordered", "qty", "units"],
    "price": ["price", "unit_price", "unitprice"],
    "grand_total": ["grand_total", "total", "amount", "order_total", "total_amount", "revenue"],
    "payment_method": ["payment_method", "payment", "payment_type"],
    "order_status": ["order_status", "status", "orderstatus"],
    "customer_since": ["customer_since", "customersince", "signup_date"],
}

DATE_COLUMNS = ["order_date", "customer_since"]
NUMERIC_COLUMNS = ["quantity", "price", "grand_total"]

# Canonical spellings for order status values (lowercase, snake_case after normalization).
STATUS_CANONICAL = {
    "complete": "completed",
    "canceled": "cancelled",
    "order_refunded": "refunded",
    "refund": "refunded",
    "closed": "closed",
    "pending": "pending",
    "processing": "processing",
    "received": "received",
    "cod": "cod",
}
# Orders that did not turn into revenue. "fraud" appears in the Kaggle data.
CANCELLED_STATUSES = {"cancelled", "refunded", "order_refunded", "fraud"}


def normalize_header(name: object) -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", str(name).strip()).strip("_").lower()
    return s


def map_columns(columns: list[str]) -> tuple[dict[str, str], list[str]]:
    """Return ({source_column: standard_column}, unmapped_source_columns). First match wins."""
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    normalized = {col: normalize_header(col) for col in columns}
    for standard, aliases in ALIASES.items():
        for alias in aliases:
            match = next((c for c, n in normalized.items() if n == alias and c not in mapping), None)
            if match is not None and standard not in taken:
                mapping[match] = standard
                taken.add(standard)
                break
    unmapped = [c for c in columns if c not in mapping]
    return mapping, unmapped


def _clean_text(s: pd.Series) -> pd.Series:
    s = s.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    return s.mask(s.isin(["", "nan", "NaN", "null", "NULL", "None", "#N/A", "N/A", "\\N"]))


def _clean_id(s: pd.Series) -> pd.Series:
    s = _clean_text(s)
    return s.str.replace(r"\.0+$", "", regex=True)  # "1234.0" -> "1234" (Excel artefact)


def _parse_number(s: pd.Series) -> pd.Series:
    cleaned = _clean_text(s).str.replace(r"(?i)rs\.?|pkr|[,\s$]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_date(s: pd.Series) -> pd.Series:
    text = _clean_text(s)
    # "2016-7" (year-month, as in Customer Since) -> first day of that month
    text = text.str.replace(r"^(\d{4})-(\d{1,2})$", r"\1-\2-01", regex=True)
    parsed = pd.to_datetime(text, errors="coerce", format="mixed")
    return parsed.dt.normalize()


def _slug(s: pd.Series) -> pd.Series:
    return _clean_text(s).str.lower().str.replace(r"[^0-9a-z]+", "_", regex=True).str.strip("_")


def standardize(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, str], list[str]]:
    """Return (standardized_df, renamed_raw_text_df, column_mapping, unmapped_columns).

    standardized_df always has every STANDARD_COLUMN (missing ones are all-null). The raw text
    frame is kept so validation can tell "was empty" apart from "could not be parsed".
    """
    mapping, unmapped = map_columns(list(raw.columns))
    renamed = raw[list(mapping)].rename(columns=mapping)
    for col in STANDARD_COLUMNS:
        if col not in renamed:
            renamed[col] = pd.Series([None] * len(raw), index=raw.index, dtype="object")
    text = renamed[STANDARD_COLUMNS].apply(_clean_text)

    out = pd.DataFrame(index=raw.index)
    for col in ("invoice_number", "sku", "customer_id"):
        out[col] = _clean_id(renamed[col])
    out["category"] = _clean_text(renamed["category"])
    out["payment_method"] = _slug(renamed["payment_method"])
    status = _slug(renamed["order_status"])
    out["order_status"] = status.map(lambda v: STATUS_CANONICAL.get(v, v) if isinstance(v, str) else v)
    for col in NUMERIC_COLUMNS:
        out[col] = _parse_number(renamed[col])
    for col in DATE_COLUMNS:
        out[col] = _parse_date(renamed[col])
    return out[STANDARD_COLUMNS], text, mapping, unmapped
