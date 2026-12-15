from tests.conftest import PASSWORD, login


def test_login_and_me(client, tenants) -> None:
    headers = login(client, "owner@tenant-a.com")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["role"] == "owner"
    assert body["organization_name"] == "Tenant A"
    assert body["tenant_id"] == tenants["a"]["tenant"].tenant_id


def test_login_is_case_insensitive(client, tenants) -> None:
    res = client.post("/api/auth/login", json={"email": "OWNER@TENANT-A.COM", "password": PASSWORD})
    assert res.status_code == 200


def test_wrong_password_uses_error_envelope(client, tenants) -> None:
    res = client.post("/api/auth/login", json={"email": "owner@tenant-a.com", "password": "nope"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "unauthorized"


def test_missing_and_bad_credentials(client, tenants) -> None:
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.get("/api/data/uploads", headers={"X-API-Key": "dcy_wrong"}).status_code == 401


def test_validation_error_envelope(client) -> None:
    res = client.post("/api/auth/login", json={"email": "someone@x.com"})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"


def test_api_key_lifecycle_owner_only(client, tenants) -> None:
    owner = login(client, "owner@tenant-a.com")
    manager = login(client, "manager@tenant-a.com")
    assert client.post("/api/auth/api-keys", json={"name": "x"}, headers=manager).status_code == 403

    created = client.post("/api/auth/api-keys", json={"name": "CRM"}, headers=owner)
    assert created.status_code == 201
    key = created.json()["api_key"]
    assert key.startswith("dcy_")
    assert client.get("/api/data/uploads", headers={"X-API-Key": key}).status_code == 200

    key_id = created.json()["api_key_id"]
    assert client.delete(f"/api/auth/api-keys/{key_id}", headers=owner).status_code == 204
    assert client.get("/api/data/uploads", headers={"X-API-Key": key}).status_code == 401


def test_api_key_cannot_call_user_only_endpoint(client, tenants) -> None:
    res = client.get("/api/auth/me", headers={"X-API-Key": tenants["a"]["api_key"]})
    assert res.status_code == 403
