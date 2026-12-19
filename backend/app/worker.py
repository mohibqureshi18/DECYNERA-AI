"""Celery app and background tasks (Gantt task 22). Redis is the broker.

Run a worker:  celery -A app.worker worker --loglevel=info
With CELERY_EAGER=true tasks run inline, so no worker is needed (tests, quick local runs).
"""

import logging
import uuid

from celery import Celery

from app.core.config import get_settings
from app.database.session import SessionLocal

settings = get_settings()
log = logging.getLogger(__name__)

celery_app = Celery("decynera", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_always_eager=settings.celery_eager,
    task_eager_propagates=True,
    task_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


@celery_app.task(name="data.process_upload")
def process_upload_task(upload_id: str) -> str:
    from app.services.ingestion import run_upload

    with SessionLocal() as db:
        upload = run_upload(db, uuid.UUID(upload_id))
        return upload.status.value
