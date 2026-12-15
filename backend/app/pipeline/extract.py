"""Step 2, Data Extraction: turn an uploaded CSV, Excel or JSON file into a DataFrame."""

import io
import json
from pathlib import PurePath

import pandas as pd

SUPPORTED = {".csv": "csv", ".xlsx": "excel", ".json": "json"}


class ExtractionError(ValueError):
    pass


def detect_file_type(filename: str) -> str:
    ext = PurePath(filename).suffix.lower()
    if ext == ".xls":
        raise ExtractionError("Old .xls files are not supported. Save the sheet as .xlsx or .csv.")
    if ext not in SUPPORTED:
        raise ExtractionError(f"Unsupported file type '{ext or filename}'. Use CSV, XLSX or JSON.")
    return SUPPORTED[ext]


def extract(content: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    file_type = detect_file_type(filename)
    if not content:
        raise ExtractionError("The file is empty.")
    try:
        if file_type == "csv":
            df = _read_csv(content)
        elif file_type == "excel":
            df = pd.read_excel(io.BytesIO(content), dtype=str, engine="openpyxl")
        else:
            df = _read_json(content)
    except ExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"Could not read the {file_type.upper()} file: {exc}") from exc

    df = df.dropna(how="all")
    if df.empty:
        raise ExtractionError("The file has no data rows.")
    return df.reset_index(drop=True), file_type


def _read_csv(content: bytes) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(content), dtype=str, encoding=encoding, low_memory=False)
        except UnicodeDecodeError:
            continue
    raise ExtractionError("Could not decode the CSV file. Save it as UTF-8.")


def _read_json(content: bytes) -> pd.DataFrame:
    data = json.loads(content)
    if isinstance(data, dict):
        for key in ("records", "data", "orders", "items"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise ExtractionError('JSON must be a list of objects, or {"records": [...]}.')
    return pd.DataFrame(data).astype("string").astype(object).where(lambda d: d.notna(), None)
