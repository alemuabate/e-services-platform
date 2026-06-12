import os
from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "application-engine-workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

# Optional configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    imports=["app.workers.tasks"]
)

# Scheduled tasks (Celery Beat)
celery_app.conf.beat_schedule = {
    "check-sla-breaches-every-hour": {
        "task": "app.workers.tasks.check_sla_breaches",
        "schedule": 3600.0,  # runs hourly
    },
}
