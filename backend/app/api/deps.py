"""Authentication and tenant resolution (API workflow steps 3-5).

A request is authenticated by either a JWT bearer token (web app users) or an X-API-Key header
(external business apps). Either way the result is a Principal whose tenant_id is the ONLY
tenant the request may touch.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import jwt
from fastapi import Depends, Security
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import decode_access_token, hash_api_key
from app.database.session import get_db
from app.models import ApiKey, User

bearer_scheme = HTTPBearer(auto_error=False, scheme_name="bearerAuth")
api_key_scheme = APIKeyHeader(name="X-API-Key", auto_error=False, scheme_name="apiKeyAuth")

# Roles: owner > manager > member. API keys act as "api" with upload + intelligence rights.
ROLE_RANK = {"member": 1, "api": 2, "manager": 2, "owner": 3}


@dataclass(frozen=True)
class Principal:
    tenant_id: int
    role: str
    user_id: int | None = None
    api_key_id: int | None = None

    @property
    def is_user(self) -> bool:
        return self.user_id is not None


def _unauthorized(message: str = "Invalid or missing credentials") -> AppError:
    return AppError(401, message)


def get_principal(
    bearer: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    api_key: str | None = Security(api_key_scheme),
    db: Session = Depends(get_db),
) -> Principal:
    if bearer is not None:
        try:
            claims = decode_access_token(bearer.credentials)
        except jwt.ExpiredSignatureError:
            raise _unauthorized("Token expired") from None
        except jwt.PyJWTError:
            raise _unauthorized("Invalid token") from None
        user = db.get(User, int(claims["sub"]))
        if user is None or not user.is_active or user.tenant_id != claims.get("tid"):
            raise _unauthorized("User not found or inactive")
        return Principal(tenant_id=user.tenant_id, role=user.role.value, user_id=user.user_id)

    if api_key:
        key = db.scalar(
            select(ApiKey).where(ApiKey.key_hash == hash_api_key(api_key), ApiKey.is_active.is_(True))
        )
        if key is None:
            raise _unauthorized("Invalid API key")
        key.last_used_at = datetime.now(UTC)
        db.commit()
        return Principal(tenant_id=key.tenant_id, role="api", api_key_id=key.api_key_id)

    raise _unauthorized()


def require_roles(*roles: str) -> Callable[[Principal], Principal]:
    def checker(principal: Principal = Depends(get_principal)) -> Principal:
        if principal.role not in roles:
            raise AppError(403, f"This action needs one of these roles: {', '.join(roles)}")
        return principal

    return checker


def require_user(principal: Principal = Depends(get_principal)) -> Principal:
    if not principal.is_user:
        raise AppError(403, "This endpoint is for signed-in users, not API keys")
    return principal
