import pandas as pd

from app.pipeline.features import category_breakdown, customer_features, revenue_trend
from app.pipeline.standardize import map_columns, normalize_header, standardize


def test_normalize_header() -> None:
    assert normalize_header(" Grand Total ") == "grand_total"
    assert normalize_header("Customer ID") == "customer_id"
    assert normalize_header("M-Y") == "m_y"


def test_map_columns_spec_and_kaggle_names() -> None:
    mapping, unmapped = map_columns(["InvoiceNo", "Order Date", "Grand Total", "category_name_1", "MV", "status"])
    assert mapping == {
        "InvoiceNo": "invoice_number",
        "Order Date": "order_date",
        "Grand Total": "grand_total",
        "category_name_1": "category",
        "status": "order_status",
    }
    assert unmapped == ["MV"]


def test_standardize_values() -> None:
    raw = pd.DataFrame({
        "Order Date": ["7/1/2016", "2016-07-02", "garbage"],
        "Grand Total": ["Rs. 1,200", "300.5", "x"],
        "Customer ID": ["12.0", " 13 ", None],
        "Status": ["Canceled", "complete", "order_refunded"],
        "Payment Method": ["Easypay MA", "cod", None],
        "Customer Since": ["2016-7", None, "2017-12"],
    })
    std, text, *_ = standardize(raw)
    assert std["grand_total"].tolist()[:2] == [1200.0, 300.5]
    assert pd.isna(std["grand_total"][2])
    assert std["customer_id"].tolist()[:2] == ["12", "13"]
    assert std["order_status"].tolist() == ["cancelled", "completed", "refunded"]
    assert std["payment_method"][0] == "easypay_ma"
    assert std["order_date"][0] == pd.Timestamp("2016-07-01")
    assert pd.isna(std["order_date"][2]) and text["order_date"][2] == "garbage"
    assert std["customer_since"][0] == pd.Timestamp("2016-07-01")


def _records() -> pd.DataFrame:
    return pd.DataFrame({
        "customer_id": ["A", "A", "A", "B"],
        "invoice_number": ["1", "1", "2", "3"],
        "order_date": pd.to_datetime(["2018-01-01", "2018-01-01", "2018-01-20", "2018-01-10"]),
        "grand_total": [100.0, 50.0, 25.0, 80.0],
        "quantity": [1, 2, 1, 1],
        "category": ["X", "Y", "X", "X"],
        "order_status": ["completed", "completed", "completed", "cancelled"],
        "customer_since": pd.to_datetime([None, None, None, "2017-12-01"]),
    })


def test_customer_features() -> None:
    f = customer_features(_records()).set_index("customer_id")
    a, b = f.loc["A"], f.loc["B"]
    assert (a.frequency, a.monetary, a.recency, a.total_items, a.distinct_categories) == (2, 175.0, 1, 4, 2)
    assert a.avg_order_value == 87.5 and a.cancellation_rate == 0
    assert (b.frequency, b.monetary, b.cancellation_rate) == (0, 0.0, 1.0)
    assert b.tenure_days == 51  # 2017-12-01 to snapshot 2018-01-21


def test_trend_and_categories() -> None:
    trend = revenue_trend(_records())
    assert trend["revenue"].tolist() == [175.0]
    assert trend["orders"].tolist() == [2]
    cats = category_breakdown(_records()).set_index("category")
    assert cats.loc["X", "revenue"] == 125.0


def test_order_level_totals_are_split_across_lines() -> None:
    from app.pipeline.validate import split_order_totals

    df = pd.DataFrame({
        "invoice_number": ["A", "A", "A", "B", "C", "C"],
        "price": [100.0, 300.0, None, 50.0, 0.0, 0.0],
        "quantity": [1, 1, 1, 1, 1, 1],
        "grand_total": [500.0, 500.0, 500.0, 50.0, 90.0, 90.0],
    })
    out, n = split_order_totals(df)
    assert n == 2
    assert out.groupby("invoice_number")["grand_total"].sum().to_dict() == {"A": 500.0, "B": 50.0, "C": 90.0}
    assert out["grand_total"].tolist()[3:] == [50.0, 45.0, 45.0]
    assert out["grand_total"][1] > out["grand_total"][0]  # bigger item gets a bigger share


def test_line_level_totals_are_left_alone() -> None:
    from app.pipeline.validate import split_order_totals

    df = pd.DataFrame({"invoice_number": ["A", "A", "B", "B"], "price": [1.0, 2.0, 3.0, 4.0],
                       "quantity": [1, 1, 1, 1], "grand_total": [1.0, 2.0, 3.0, 4.0]})
    out, n = split_order_totals(df)
    assert n == 0 and out["grand_total"].tolist() == [1.0, 2.0, 3.0, 4.0]
