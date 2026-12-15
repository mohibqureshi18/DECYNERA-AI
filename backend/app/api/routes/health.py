import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.health import HealthResponse

router = APIRouter(tags=["system"])
log = logging.getLogger(__name__)


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Liveness plus a database connectivity check. Returns 200 even if the DB is down."""
    try:
        db.execute(text("SELECT 1"))
        database = "up"
    except Exception as exc:  # noqa: BLE001
        log.warning("Database health check failed: %s", exc)
        database = "down"
    return HealthResponse(
        status="ok" if database == "up" else "degraded",
        app=settings.app_name,
        version=settings.version,
        environment=settings.environment,
        mock_mode=settings.mock_mode,
        database=database,
    )
