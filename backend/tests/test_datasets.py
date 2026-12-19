"""Dataset scope (analysis per upload) and deleting an upload."""

import io

from sqlalchemy import func, select

from app.models import BusinessRecord, Customer
from app.scripts.generate_sample_data import generate
from tests.conftest import login


def _csv(rows: int, seed: int) -> bytes:
    return generate(rows, seed=seed).to_csv(index=False).encode()


def _upload(client, headers, content: bytes, name: str) -> dict:
    res = client.post("/api/data/upload", headers=headers, files={"file": (name, io.BytesIO(content))})
    assert res.status_code == 202 and res.json()["status"] == "completed", res.text
    return res.json()


def _revenue(client, headers, upload_id=None) -> float:
    q = "/api/dashboard/kpis?period=all" + (f"&upload_id={upload_id}" if upload_id else "")
    res = client.get(q, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()["kpis"]["total_revenue"]


def test_each_analysis_can_use_one_dataset(client, tenants) -> None:
    h = login(client, "owner@tenant-a.com")
    a = _upload(client, h, _csv(1500, 1), "jan.csv")
    b = _upload(client, h, _csv(1200, 2), "feb.csv")

    rev_a, rev_b = _revenue(client, h, a["upload_id"]), _revenue(client, h, b["upload_id"])
    assert abs(_revenue(client, h) - (rev_a + rev_b)) < 1

    kpis = client.get(f"/api/dashboard/kpis?period=all&upload_id={a['upload_id']}", headers=h).json()
    assert kpis["dataset"]["filename"] == "jan.csv" and kpis["dataset"]["rows_loaded"] == a["rows_loaded"]
    assert client.get("/api/dashboard/kpis?period=all", headers=h).json()["dataset"] is None
    sales = client.get(f"/api/dashboard/sales?period=all&upload_id={b['upload_id']}", headers=h).json()
    assert sales["dataset"]["filename"] == "feb.csv"

    rfm_a = client.get(f"/api/customers/rfm?upload_id={a['upload_id']}", headers=h).json()
    assert rfm_a["dataset"]["upload_id"] == a["upload_id"]
    assert rfm_a["customers"] == a["customers_updated"]
    page = client.get(f"/api/customers?upload_id={a['upload_id']}&page_size=5&sort=-monetary", headers=h).json()
    assert page["meta"]["total"] == a["customers_updated"]
    money = [c["monetary"] for c in page["items"]]
    assert money == sorted(money, reverse=True)
    one = page["items"][0]["customer_id"]
    assert client.get(f"/api/customers/{one}?upload_id={a['upload_id']}", headers=h).json()["customer_id"] == one


def test_dataset_must_belong_to_tenant(client, tenants) -> None:
    a = _upload(client, login(client, "owner@tenant-a.com"), _csv(300, 3), "a.csv")
    hb = login(client, "owner@tenant-b.com")
    for path in ("/api/dashboard/kpis", "/api/customers/rfm", "/api/customers"):
        res = client.get(f"{path}?upload_id={a['upload_id']}", headers=hb)
        assert res.status_code == 404 and res.json()["error"]["code"] == "dataset_not_found"
    assert client.delete(f"/api/data/uploads/{a['upload_id']}", headers=hb).status_code == 404


def test_train_on_one_dataset(client, tenants) -> None:
    h = login(client, "owner@tenant-a.com")
    a = _upload(client, h, _csv(3000, 4), "big.csv")
    _upload(client, h, _csv(400, 5), "small.csv")
    res = client.post(f"/api/customers/churn/train?upload_id={a['upload_id']}", headers=h)
    assert res.status_code == 201, res.text
    assert res.json()["trained_on"] == {"scope": "upload", "upload_id": a["upload_id"], "filename": "big.csv", "deleted": False}
    # The active model scores customers in every dataset view.
    rfm = client.get(f"/api/customers/rfm?upload_id={a['upload_id']}", headers=h).json()
    assert rfm["churn"]["scored_customers"] == rfm["customers"]

    client.delete(f"/api/data/uploads/{a['upload_id']}", headers=h)
    model = client.get("/api/customers/churn/model", headers=h).json()
    assert model["trained_on"]["deleted"] is True and model["trained_on"]["filename"] == "big.csv"


def test_same_file_twice_is_flagged(client, tenants) -> None:
    h = login(client, "owner@tenant-a.com")
    content = _csv(300, 6)
    first = _upload(client, h, content, "orders.csv")
    assert "duplicate_of" not in first["report"]
    second = _upload(client, h, content, "orders-again.csv")
    assert second["report"]["duplicate_of"]["upload_id"] == first["upload_id"]
    assert any("same file" in w for w in second["report"]["warnings"])


def test_delete_upload_removes_its_data(client, tenants, db) -> None:
    h = login(client, "owner@tenant-a.com")
    a = _upload(client, h, _csv(1500, 7), "a.csv")
    b = _upload(client, h, _csv(1000, 8), "b.csv")
    rev_b = _revenue(client, h, b["upload_id"])

    member = login(client, "member@tenant-a.com")
    assert client.delete(f"/api/data/uploads/{a['upload_id']}", headers=member).status_code == 403

    res = client.delete(f"/api/data/uploads/{a['upload_id']}", headers=h)
    assert res.status_code == 200, res.text
    assert res.json()["rows_deleted"] == a["rows_loaded"]
    assert client.get(f"/api/data/uploads/{a['upload_id']}", headers=h).status_code == 404
    assert client.get(f"/api/dashboard/kpis?upload_id={a['upload_id']}", headers=h).status_code == 404
    assert abs(_revenue(client, h) - rev_b) < 1  # "all datasets" is now only b
    db.expire_all()
    customers = db.scalar(select(func.count()).select_from(Customer).where(Customer.tenant_id == tenants["a"]["tenant"].tenant_id))
    assert customers == b["customers_updated"] == res.json()["customers_remaining"]

    client.delete(f"/api/data/uploads/{b['upload_id']}", headers=h)
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(BusinessRecord)) == 0
    assert db.scalar(select(func.count()).select_from(Customer)) == 0
    res = client.get("/api/dashboard/kpis", headers=h)
    assert res.status_code == 404 and res.json()["error"]["code"] == "no_data"
    assert client.get("/api/data/uploads", headers=h).json()["meta"]["total"] == 0
