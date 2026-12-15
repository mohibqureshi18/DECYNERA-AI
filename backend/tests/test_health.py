def test_health_returns_status(client) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "up"
    assert "mock_mode" in body


def test_all_tenant_scoped_tables_have_tenant_id() -> None:
    import app.models  # noqa: F401
    from app.database.base import Base

    for name, table in Base.metadata.tables.items():
        if name == "tenants":
            continue
        assert "tenant_id" in table.c, f"{name} is missing tenant_id"
