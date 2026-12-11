"""Celery application configuration with Redis broker and periodic IMAP sync beat schedule."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "industrial_ai_maildesk",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_always_eager=settings.CELERY_ALWAYS_EAGER,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "poll-active-email-accounts": {
            "task": "app.workers.tasks.sync_all_active_accounts_task",
            "schedule": float(settings.EMAIL_POLL_INTERVAL_SECONDS),
        }
    },
)
