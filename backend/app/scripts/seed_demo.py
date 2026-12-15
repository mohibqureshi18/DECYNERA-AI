"""Create a demo tenant, three users (one per role) and an API key.

Usage: python -m app.scripts.seed_demo
Passwords come from DEMO_PASSWORD (default "Demo@12345"). Safe to run twice.
"""

import os

from sqlalchemy import select

from app.core.security import generate_api_key, hash_password
from app.database.session import SessionLocal
from app.models import ApiKey, Tenant, User
from app.models.enums import UserRole

ORG = "Demo Store"
USERS = [
    ("Owner Demo", "owner@demo.decynera.ai", UserRole.owner),
    ("Manager Demo", "manager@demo.decynera.ai", UserRole.manager),
    ("Member Demo", "member@demo.decynera.ai", UserRole.member),
]


def main() -> None:
    password = os.getenv("DEMO_PASSWORD", "Demo@12345")
    with SessionLocal() as db:
        tenant = db.scalar(select(Tenant).where(Tenant.organization_name == ORG))
        if tenant is None:
            tenant = Tenant(organization_name=ORG)
            db.add(tenant)
            db.flush()
        for name, email, role in USERS:
            if db.scalar(select(User).where(User.email == email)) is None:
                db.add(User(tenant_id=tenant.tenant_id, name=name, email=email,
                            password_hash=hash_password(password), role=role))
        new_key = None
        if db.scalar(select(ApiKey).where(ApiKey.tenant_id == tenant.tenant_id)) is None:
            full, prefix, key_hash = generate_api_key()
            db.add(ApiKey(tenant_id=tenant.tenant_id, name="Demo integration", key_prefix=prefix, key_hash=key_hash))
            new_key = full
        db.commit()

    print(f"Tenant: {ORG} (id {tenant.tenant_id})")
    for _, email, role in USERS:
        print(f"  {role.value:<8} {email}  password: {password}")
    if new_key:
        print(f"API key (shown once): {new_key}")
    else:
        print("API key already exists; create another with POST /api/auth/api-keys")


if __name__ == "__main__":
    main()
