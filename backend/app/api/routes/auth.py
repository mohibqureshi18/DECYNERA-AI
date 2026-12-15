from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_roles, require_user
from app.core.errors import AppError
from app.core.security import create_access_token, generate_api_key, verify_password
from app.database.session import get_db
from app.models import ApiKey, Tenant, User
from app.schemas.auth import ApiKeyCreate, ApiKeyCreated, ApiKeyOut, LoginRequest, LoginResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_out(db: Session, user: User) -> UserOut:
    tenant = db.get(Tenant, user.tenant_id)
    out = UserOut.model_validate(user)
    out.organization_name = tenant.organization_name if tenant else None
    return out


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise AppError(401, "Incorrect email or password")
    token, expires_in = create_access_token(user.user_id, user.tenant_id, user.role.value)
    return LoginResponse(access_token=token, expires_in=expires_in, user=_user_out(db, user))


@router.get("/me", response_model=UserOut)
def me(principal: Principal = Depends(require_user), db: Session = Depends(get_db)) -> UserOut:
    user = db.get(User, principal.user_id)
    return _user_out(db, user)


@router.get("/api-keys", response_model=list[ApiKeyOut])
def list_api_keys(
    principal: Principal = Depends(require_roles("owner")), db: Session = Depends(get_db)
) -> list[ApiKey]:
    return list(db.scalars(select(ApiKey).where(ApiKey.tenant_id == principal.tenant_id).order_by(ApiKey.api_key_id)))


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
def create_api_key(
    body: ApiKeyCreate,
    principal: Principal = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> ApiKeyCreated:
    full, prefix, key_hash = generate_api_key()
    key = ApiKey(tenant_id=principal.tenant_id, name=body.name, key_prefix=prefix, key_hash=key_hash)
    db.add(key)
    db.commit()
    db.refresh(key)
    return ApiKeyCreated(**ApiKeyOut.model_validate(key).model_dump(), api_key=full)


@router.delete("/api-keys/{api_key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(
    api_key_id: int,
    principal: Principal = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> None:
    key = db.scalar(select(ApiKey).where(ApiKey.api_key_id == api_key_id, ApiKey.tenant_id == principal.tenant_id))
    if key is None:
        raise AppError(404, "API key not found")
    key.is_active = False
    db.commit()



