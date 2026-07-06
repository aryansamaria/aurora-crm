"""Celery tasks: webhook delivery, automation execution, scheduled jobs."""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone

import httpx
from sqlalchemy import select

from app.core.logging import get_logger
from app.workers.celery_app import celery_app
from app.workers.db import worker_session

logger = get_logger("tasks")


@celery_app.task(name="app.workers.tasks.deliver_webhook", max_retries=3, bind=True)
def deliver_webhook(self, delivery_id: str) -> dict:  # type: ignore[no-untyped-def]
    from app.models.automation import Webhook, WebhookDelivery

    with worker_session() as db:
        delivery = db.get(WebhookDelivery, delivery_id)
        if delivery is None:
            return {"status": "missing"}
        webhook = db.get(Webhook, delivery.webhook_id)
        if webhook is None or not webhook.is_active:
            return {"status": "inactive"}

        body = json.dumps(delivery.payload, default=str)
        signature = hmac.new(
            webhook.secret.encode(), body.encode(), hashlib.sha256
        ).hexdigest()
        delivery.attempts += 1
        try:
            resp = httpx.post(
                webhook.target_url,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Aurora-Event": delivery.event,
                    "X-Aurora-Signature": f"sha256={signature}",
                },
                timeout=10,
            )
            delivery.status_code = resp.status_code
            delivery.response_body = resp.text[:2000]
            delivery.success = 200 <= resp.status_code < 300
        except Exception as exc:
            delivery.success = False
            delivery.response_body = str(exc)[:2000]
            logger.warning("webhook.delivery_failed", delivery_id=delivery_id, error=str(exc))
        return {"status": "ok" if delivery.success else "failed"}


@celery_app.task(name="app.workers.tasks.trigger_automations")
def trigger_automations(org_id: str, event: str, entity_type: str, entity_id: str) -> dict:
    from app.services.automation_runner import run_matching_workflows

    with worker_session() as db:
        count = run_matching_workflows(db, org_id, event, entity_type, entity_id)
    return {"triggered": count}


@celery_app.task(name="app.workers.tasks.run_scheduled_automations")
def run_scheduled_automations() -> dict:
    from app.models.automation import Workflow
    from app.models.enums import WorkflowTrigger
    from app.services.automation_runner import execute_workflow

    with worker_session() as db:
        stmt = select(Workflow).where(
            Workflow.trigger == WorkflowTrigger.SCHEDULED,
            Workflow.is_active.is_(True),
            Workflow.deleted_at.is_(None),
        )
        workflows = list(db.execute(stmt).scalars().all())
        for wf in workflows:
            execute_workflow(db, wf, entity_id=None)
    return {"processed": len(workflows)}


@celery_app.task(name="app.workers.tasks.process_due_activities")
def process_due_activities() -> dict:
    from app.models.crm import Activity
    from app.models.enums import ActivityStatus

    now = datetime.now(timezone.utc)
    with worker_session() as db:
        stmt = select(Activity).where(
            Activity.status == ActivityStatus.PLANNED,
            Activity.due_at.is_not(None),
            Activity.due_at < now,
            Activity.deleted_at.is_(None),
        )
        overdue = list(db.execute(stmt).scalars().all())
        for act in overdue:
            act.status = ActivityStatus.OVERDUE
    return {"overdue": len(overdue)}


@celery_app.task(name="app.workers.tasks.refresh_lead_scores")
def refresh_lead_scores() -> dict:
    from app.models.crm import Lead
    from app.models.enums import LeadStatus
    from app.services.lead import LeadService

    with worker_session() as db:
        stmt = select(Lead).where(
            Lead.status != LeadStatus.CONVERTED, Lead.deleted_at.is_(None)
        )
        leads = list(db.execute(stmt).scalars().all())
        svc = LeadService(db)  # type: ignore[arg-type]
        for lead in leads:
            lead.score = svc.score_lead(lead)
    return {"rescored": len(leads)}
