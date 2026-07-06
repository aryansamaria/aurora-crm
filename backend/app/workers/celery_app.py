"""Celery application for background jobs and scheduled automation."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "aurora",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,
    task_soft_time_limit=270,
    worker_max_tasks_per_child=200,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
)

celery_app.conf.beat_schedule = {
    "run-scheduled-automations": {
        "task": "app.workers.tasks.run_scheduled_automations",
        "schedule": crontab(minute="*"),
    },
    "process-due-activities": {
        "task": "app.workers.tasks.process_due_activities",
        "schedule": crontab(minute="*/5"),
    },
    "refresh-lead-scores": {
        "task": "app.workers.tasks.refresh_lead_scores",
        "schedule": crontab(hour="*/6", minute=0),
    },
}
