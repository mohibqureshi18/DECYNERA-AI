import io
import json
from pathlib import Path

import pandas as pd
from sqlalchemy import func, select

from app.models import BusinessRecord, Customer
from app.scripts.generate_sample_data import generate
from tests.conftest import login

GOOD_CSV = (
    "InvoiceNo,SKU,Quantity,Order Date,Price,Grand Total,Customer ID,Category,Payment Method,Order Status\n"
    "INV-1,S1,2,2018-01-05,100,200,C1,Books,cod,complete\n"
    "INV-1,S2,1,2018-01-05,50,50,C1,Books,cod,complete\n"
    "INV-2,S3,1,2018-02-10,300,300,C2,Appliances,Easypay,canceled\n"
    "INV-3,S1,1,2018-03-01,100,,C2,Books,cod,complete\n"
    "INV-4,S1,1,,100,100,C3,Books,cod,complete\n"
    "INV-5,S1,1,2018-03-02,-100,-100,C3,Books,cod,complete\n"
    "INV-1,S1,2,2018-01-05,100,200,C1,Books,cod,complete\n"
)


def upload(client, headers, name, content: bytes):
    return client.post("/api/data/upload", headers=headers, files={"file": (name, io.BytesIO(content))})


def test_csv_upload_report(client, tenants, db) -> None:
    res = upload(client, login(client, "manager@tenant-a.com"), "orders.csv", GOOD_CSV.encode())
    assert res.status_code == 202, res.text
    body = res.json()
    assert body["status"] == "completed"
    assert body["rows_received"] == 7
    assert body["rows_loaded"] == 4  # INV-1 x2, INV-2, INV-3 (total derived)
    assert body["rows_rejected"] == 3
    report = body["report"]
    assert report["duplicate_rows"] == 1
    assert report["rejection_reasons"]["missing order_date"] == 1
    assert report["rejection_reasons"]["negative price"] == 1
    assert report["column_mapping"]["Grand Total"] == "grand_total"
    assert any("price x quantity" in w for w in report["warnings"])

    tid = tenants["a"]["tenant"].tenant_id
    assert db.scalar(select(func.count()).select_from(BusinessRecord).where(BusinessRecord.tenant_id == tid)) == 4
    customers = {c.customer_id: c for c in db.scalars(select(Customer).where(Customer.tenant_id == tid))}
    assert set(customers) == {"C1", "C2"}
    c1, c2 = customers["C1"], customers["C2"]
    assert c1.frequency == 1 and float(c1.monetary) == 250.0
    assert c2.frequency == 1 and float(c2.monetary) == 100.0  # cancelled INV-2 excluded
    assert c2.cancellation_rate == 0.5
    assert c2.recency == 1 and c1.recency == 56  # snapshot = 2018-03-02


def test_member_cannot_upload(client, tenants) -> None:
    res = upload(client, login(client, "member@tenant-a.com"), "orders.csv", GOOD_CSV.encode())
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden"


def test_api_key_can_upload(client, tenants) -> None:
    res = upload(client, {"X-API-Key": tenants["a"]["api_key"]}, "orders.csv", GOOD_CSV.encode())
    assert res.status_code == 202
    assert res.json()["status"] == "completed"


def test_tenant_isolation(client, tenants, db) -> None:
    a = login(client, "owner@tenant-a.com")
    b = login(client, "owner@tenant-b.com")
    upload_id = upload(client, a, "orders.csv", GOOD_CSV.encode()).json()["upload_id"]

    assert client.get(f"/api/data/uploads/{upload_id}", headers=a).status_code == 200
    assert client.get(f"/api/data/uploads/{upload_id}", headers=b).status_code == 404
    assert client.get("/api/data/uploads", headers=b).json()["meta"]["total"] == 0
    assert client.get("/api/data/uploads", headers={"X-API-Key": tenants["b"]["api_key"]}).json()["meta"]["total"] == 0

    tid_b = tenants["b"]["tenant"].tenant_id
    assert db.scalar(select(func.count()).select_from(Customer).where(Customer.tenant_id == tid_b)) == 0


def test_missing_required_columns_fails_cleanly(client, tenants) -> None:
    res = upload(client, login(client, "owner@tenant-a.com"), "bad.csv", b"foo,bar\n1,2\n")
    assert res.status_code == 202
    body = res.json()
    assert body["status"] == "failed"
    assert "order_date" in body["report"]["missing_required_columns"]


def test_unsupported_and_empty_files(client, tenants) -> None:
    h = login(client, "owner@tenant-a.com")
    assert upload(client, h, "notes.txt", b"hello").json()["status"] == "failed"
    assert upload(client, h, "empty.csv", b"").json()["status"] == "failed"


def test_json_and_excel_uploads(client, tenants) -> None:
    h = login(client, "owner@tenant-a.com")
    df = pd.read_csv(io.StringIO(GOOD_CSV))
    payload = json.dumps({"records": json.loads(df.to_json(orient="records"))}).encode()
    assert upload(client, h, "orders.json", payload).json()["rows_loaded"] == 4

    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    assert upload(client, h, "orders.xlsx", buf.getvalue()).json()["rows_loaded"] == 4


def test_reupload_updates_customer_features(client, tenants, db) -> None:
    h = login(client, "owner@tenant-a.com")
    upload(client, h, "orders.csv", GOOD_CSV.encode())
    more = "InvoiceNo,Order Date,Grand Total,Customer ID,Order Status\nINV-9,2018-04-01,500,C1,complete\n"
    res = upload(client, h, "more.csv", more.encode()).json()
    assert res["customers_updated"] == 1
    c1 = db.scalar(select(Customer).where(Customer.customer_id == "C1"))
    db.refresh(c1)
    assert c1.frequency == 2 and float(c1.monetary) == 750.0 and c1.recency == 1


def test_kaggle_shaped_synthetic_file(client, tenants) -> None:
    csv = generate(600).to_csv(index=False).encode()
    body = upload(client, login(client, "owner@tenant-a.com"), "synthetic.csv", csv).json()
    assert body["status"] == "completed"
    mapping = body["report"]["column_mapping"]
    assert mapping["created_at"] == "order_date"
    assert mapping["qty_ordered"] == "quantity"
    assert mapping["Customer ID"] == "customer_id"
    assert body["rows_rejected"] > 0
    assert body["customers_updated"] > 10


def test_committed_sample_file_exists() -> None:
    assert (Path(__file__).parents[1] / "sample_data" / "synthetic_orders_sample.csv").exists()
