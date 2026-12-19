"""Tests run on SQLite in memory by default. Set TEST_DATABASE_URL to run them on PostgreSQL."""

import os
import tempfile

# Must be set before the app is imported: background jobs run inline, files go to a temp dir.
_TMP = tempfile.mkdtemp(prefix="decynera-test-")
os.environ["CELERY_EAGER"] = "true"
os.environ["UPLOAD_DIR"] = os.path.join(_TMP, "uploads")
os.environ["MODEL_DIR"] = os.path.join(_TMP, "models")
os.environ.setdefault("MOCK_MODE", "false")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import generate_api_key, hash_password
from app.database.base import Base
from app.database.session import SessionLocal, get_db
from app.main import app
from app.models import ApiKey, Tenant, User
from app.models.enums import UserRole

PASSWORD = "Test@12345"


@pytest.fixture()
def engine():
    url = os.getenv("TEST_DATABASE_URL", "sqlite://")
    kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool} if url.startswith("sqlite") else {}
    eng = create_engine(url, **kwargs)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    SessionLocal.configure(bind=eng)  # the Celery task opens its own sessions
    from app.services.analytics_data import clear_cache

    clear_cache()
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def db(engine):
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as session:
        yield session


@pytest.fixture()
def client(engine):
    Session = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with Session() as s:
            yield s

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def tenants(db):
    """Two tenants, A and B, each with an owner, manager, member and an API key."""
    out = {}
    for label in ("a", "b"):
        t = Tenant(organization_name=f"Tenant {label.upper()}")
        db.add(t)
        db.flush()
        users = {}
        for role in UserRole:
            u = User(tenant_id=t.tenant_id, name=f"{role.value} {label}", email=f"{role.value}@tenant-{label}.com",
                     password_hash=hash_password(PASSWORD), role=role)
            db.add(u)
            users[role.value] = u
        full, prefix, h = generate_api_key()
        db.add(ApiKey(tenant_id=t.tenant_id, name="test", key_prefix=prefix, key_hash=h))
        out[label] = {"tenant": t, "users": users, "api_key": full}
    db.commit()
    return out


def login(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
