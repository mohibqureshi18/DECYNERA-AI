from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_status() -> None:
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] in {"ok", "degraded"}
    assert body["database"] in {"up", "down"}
    assert "mock_mode" in body


def test_all_tenant_scoped_tables_have_tenant_id() -> None:
    import app.models  # noqa: F401
    from app.database.base import Base

    for name, table in Base.metadata.tables.items():
        if name == "tenants":
            continue
        assert "tenant_id" in table.c, f"{name} is missing tenant_id"
