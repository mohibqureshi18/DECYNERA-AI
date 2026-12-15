"""Week 1: inspect the raw dataset before writing preprocessing (spec section 11).

Usage (from ml/):  python -m preprocessing.inspect_dataset data/raw/<file>.csv
"""

import sys

import pandas as pd


def inspect(path: str) -> None:
    df = pd.read_csv(path, low_memory=False)
    print(f"Rows: {len(df):,}  Columns: {df.shape[1]}\n")
    summary = pd.DataFrame(
        {
            "dtype": df.dtypes.astype(str),
            "missing": df.isna().sum(),
            "missing_%": (df.isna().mean() * 100).round(2),
            "unique": df.nunique(),
            "example": df.iloc[0] if len(df) else None,
        }
    )
    print(summary.to_string())
    print(f"\nFully empty rows: {df.isna().all(axis=1).sum():,}")
    print(f"Duplicate rows:   {df.duplicated().sum():,}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    inspect(sys.argv[1])
