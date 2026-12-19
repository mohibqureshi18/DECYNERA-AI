import io

import pandas as pd
from sqlalchemy import select

from app.intelligence.business import kpis, prepare, resolve_window, sales
from app.intelligence.customers import score_rfm, segment_for
from app.models import Customer
from app.scripts.generate_sample_data import generate
from tests.conftest import login


def _upload(client, headers, rows=3000, seed=7):
    csv = generate(rows, seed=seed).to_csv(index=False).encode()
    res = client.post("/api/data/upload", headers=headers, files={"file": ("orders.csv", io.BytesIO(csv))})
    assert res.status_code == 202 and res.json()["status"] == "completed", res.text
    return res.json()


def _orders():
    return prepare(pd.DataFrame({
        "invoice_number": ["1", "1", "2", "3", "4", "5"],
        "customer_id": ["A", "A", "B", "A", "C", "B"],
        "order_date": ["2018-01-10", "2018-01-10", "2018-02-15", "2018-03-20", "2018-03-25", "2018-03-30"],
        "grand_total": [100, 50, 200, 300, 400, 80],
        "quantity": [1, 1, 2, 1, 1, 1],
        "category": ["X", "Y", "X", "X", "Y", "X"],
        "payment_method": ["cod", "cod", "easypay", "cod", "cod", "easypay"],
        "order_status": ["completed", "completed", "completed", "completed", "cancelled", "completed"],
    }))


def test_kpis_and_previous_period() -> None:
    df = _orders()
    w = resolve_window(df, date_from="2018-03-01", date_to="2018-03-31")
    k = kpis(df, w)
    cur = k["current"]
    assert cur["total_revenue"] == 380.0  # 300 + 80, cancelled 400 excluded
    assert cur["total_orders"] == 2 and cur["active_customers"] == 2
    assert cur["avg_order_value"] == 190.0
    assert cur["cancellation_rate"] == round(1 / 3, 4)
    # previous window = 2018-01-29..2018-02-28 -> one order of 200
    assert k["previous"]["total_revenue"] == 200.0
    assert k["change_pct"]["total_revenue"] == 90.0


def test_default_window_ends_at_latest_order() -> None:
    w = resolve_window(_orders(), "30d")
    assert str(w.date_to.date()) == "2018-03-30" and w.days == 30


def test_sales_breakdowns() -> None:
    df = _orders()
    s = sales(df, resolve_window(df, "all"), "month")
    assert [p["period"] for p in s["series"]] == ["2018-01", "2018-02", "2018-03"]
    assert [p["revenue"] for p in s["series"]] == [150.0, 200.0, 380.0]
    assert s["by_category"][0]["category"] == "X"
    statuses = {r["order_status"]: r["orders"] for r in s["by_order_status"]}
    assert statuses == {"completed": 4, "cancelled": 1}
    assert [p["partial"] for p in s["series"]] == [True, False, True]  # data starts 10 Jan, ends 30 Mar
    weekly = sales(df, resolve_window(df, "all"), "week")["series"]
    assert sum(p["revenue"] for p in weekly) == 730.0
    assert all(pd.Timestamp(p["period"]).weekday() == 0 for p in weekly)  # weeks start on Monday


def test_segment_rules() -> None:
    assert segment_for(5, 5, 5) == "Champions"
    assert segment_for(1, 5, 5) == "Cannot Lose Them"
    assert segment_for(1, 4, 3) == "At Risk"
    assert segment_for(1, 1, 1) == "Lost"
    assert segment_for(5, 1, 1) == "New Customers"
    df = pd.DataFrame({"customer_id": list("abcdefghij"), "recency": range(10, 0, -1),
                       "frequency": range(1, 11), "monetary": range(100, 1100, 100)})
    scored = score_rfm(df).set_index("customer_id")
    assert scored.loc["j", "rfm_score"] == "555" and scored.loc["j", "customer_segment"] == "Champions"
    assert scored.loc["a", "rfm_score"] == "111" and scored.loc["a", "customer_segment"] == "Lost"


def test_dashboard_endpoints(client, tenants) -> None:
    h = login(client, "member@tenant-a.com")
    assert client.get("/api/dashboard/kpis", headers=h).json()["error"]["code"] == "no_data"
    _upload(client, login(client, "owner@tenant-a.com"))
    k = client.get("/api/dashboard/kpis?period=90d", headers=h).json()
    assert k["is_simulated"] is False and k["period"]["days"] == 90
    assert k["kpis"]["total_revenue"] > 0 and k["kpis"]["total_orders"] > 0
    s = client.get("/api/dashboard/sales?period=all&granularity=month", headers=h).json()
    assert len(s["series"]) >= 20 and s["by_category"] and s["by_payment_method"]
    assert abs(sum(c["revenue_share"] for c in s["by_category"]) - 1) < 0.01
    # other tenant still has nothing
    assert client.get("/api/dashboard/kpis", headers=login(client, "owner@tenant-b.com")).status_code == 404
    bad = client.get("/api/dashboard/sales?date_from=2018-05-01&date_to=2018-01-01", headers=h)
    assert bad.status_code == 422


def test_mock_mode_is_labelled(client, tenants, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "mock_mode", True)
    k = client.get("/api/dashboard/kpis", headers=login(client, "owner@tenant-b.com")).json()
    assert k["is_simulated"] is True and k["kpis"]["total_revenue"] > 0
    r = client.get("/api/customers/rfm", headers=login(client, "owner@tenant-b.com")).json()
    assert r["is_simulated"] is True and r["segments"]


def test_segments_after_upload_and_rfm_summary(client, tenants, db) -> None:
    _upload(client, login(client, "owner@tenant-a.com"))
    h = login(client, "member@tenant-a.com")
    r = client.get("/api/customers/rfm", headers=h).json()
    assert r["customers"] > 100 and r["churn"] is None
    assert abs(sum(s["customer_share"] for s in r["segments"]) - 1) < 0.01
    tid = tenants["a"]["tenant"].tenant_id
    assert db.scalar(select(Customer).where(Customer.tenant_id == tid, Customer.customer_segment.is_(None))) is None


def test_churn_training_scoring_and_alerts(client, tenants) -> None:
    owner = login(client, "owner@tenant-a.com")
    member = login(client, "member@tenant-a.com")
    _upload(client, owner, rows=6000)

    assert client.post("/api/customers/churn/train", headers=member).status_code == 403
    assert client.get("/api/customers/churn/model", headers=member).status_code == 404

    res = client.post("/api/customers/churn/train", headers=owner)
    assert res.status_code == 201, res.text
    m = res.json()
    assert m["version"] == 1 and m["algorithm"] in m["metrics"]["models"]
    for scores in m["metrics"]["models"].values():
        assert {"precision", "recall", "f1", "roc_auc", "pr_auc", "balanced_accuracy", "f1_macro"} <= set(scores)
    assert {"baseline_recency_rule", "baseline_everyone_churns"} <= set(m["metrics"])
    best = max(m["metrics"]["models"], key=lambda k: m["metrics"]["models"][k]["roc_auc"])
    assert m["algorithm"] == best  # selected by ROC AUC
    assert len(m["feature_importance"]) == 8

    page = client.get("/api/customers?min_churn_score=0&sort=-churn_score&page_size=5", headers=member).json()
    scores = [c["churn_score"] for c in page["items"]]
    assert scores == sorted(scores, reverse=True) and all(0 <= s <= 1 for s in scores)
    assert page["items"][0]["risk_level"] in {"low", "medium", "high"}
    r = client.get("/api/customers/rfm", headers=member).json()
    assert r["churn"]["scored_customers"] == r["customers"] and r["churn_model_version"] == 1

    # a new upload re-scores with the active model; retraining bumps the version
    _upload(client, owner, rows=300, seed=11)
    assert client.get("/api/customers?min_churn_score=0", headers=member).json()["meta"]["total"] == \
        client.get("/api/customers", headers=member).json()["meta"]["total"]
    assert client.post("/api/customers/churn/train", headers=owner).json()["version"] == 2

    # tenant B sees none of it
    b = login(client, "owner@tenant-b.com")
    assert client.get("/api/customers/churn/model", headers=b).status_code == 404
    assert client.get("/api/customers", headers=b).json()["meta"]["total"] == 0


def test_churn_needs_enough_data(client, tenants) -> None:
    owner = login(client, "owner@tenant-a.com")
    res = client.post("/api/customers/churn/train", headers=owner)
    assert res.status_code == 422 and res.json()["error"]["code"] == "insufficient_data"


def test_customer_filters(client, tenants) -> None:
    _upload(client, login(client, "owner@tenant-a.com"))
    h = login(client, "member@tenant-a.com")
    champs = client.get("/api/customers?segment=Champions&page_size=200", headers=h).json()
    assert champs["items"] and all(c["customer_segment"] == "Champions" for c in champs["items"])
    assert client.get("/api/customers?segment=Nope", headers=h).status_code == 422
    one = champs["items"][0]["customer_id"]
    assert client.get(f"/api/customers/{one}", headers=h).json()["customer_id"] == one
    found = client.get(f"/api/customers?search={one}", headers=h).json()["items"]
    assert any(c["customer_id"] == one for c in found)
    assert client.get("/api/customers/does-not-exist", headers=h).status_code == 404
