"""Celery worker configuration for background ingestion and scheduled cache refresh."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "formulalab",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "refresh-expired-source-cache-daily": {
            "task": "app.workers.celery_app.cleanup_expired_cache",
            "schedule": crontab(hour=2, minute=0),
        }
    },
)


@celery_app.task(name="app.workers.celery_app.cleanup_expired_cache")
def cleanup_expired_cache() -> dict:
    """Placeholder hook for scheduled cache invalidation; runs via Celery Beat."""
    return {"status": "scheduled_check_complete"}
