"""Domain event dispatch: fan out to webhooks and automation workflows.

Kept best-effort and non-fatal so a delivery/automation failure never breaks the
originating request. Actual HTTP delivery and workflow execution run in Celery.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.automation import Webhook, WebhookDelivery
from app.models.enums import WebhookEvent

logger = get_logger("events")


async def emit_event(
    db: AsyncSession,
    org_id: uuid.UUID,
    event: WebhookEvent | str,
    entity_type: str,
    entity_id: uuid.UUID,
    payload: dict | None = None,
) -> None:
    event_str = str(event)
    body = payload or {"entity_type": entity_type, "entity_id": str(entity_id), "event": event_str}

    # 1) Webhooks subscribed to this event
    try:
        stmt = select(Webhook).where(
            Webhook.organization_id == org_id,
            Webhook.is_active.is_(True),
            Webhook.deleted_at.is_(None),
            Webhook.events.any(event_str),
        )
        for hook in (await db.execute(stmt)).scalars():
            delivery = WebhookDelivery(webhook_id=hook.id, event=event_str, payload=body)
            db.add(delivery)
            await db.flush()
            _enqueue_webhook(delivery.id)
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("events.webhook_dispatch_failed", error=str(exc))

    # 2) Automation workflows keyed to this entity/trigger
    try:
        _enqueue_automation(org_id, event_str, entity_type, entity_id)
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("events.automation_dispatch_failed", error=str(exc))


def _enqueue_webhook(delivery_id: uuid.UUID) -> None:
    try:
        from app.workers.tasks import deliver_webhook

        deliver_webhook.delay(str(delivery_id))
    except Exception as exc:  # pragma: no cover - broker optional in tests
        logger.debug("events.webhook_enqueue_skipped", error=str(exc))


def _enqueue_automation(
    org_id: uuid.UUID, event: str, entity_type: str, entity_id: uuid.UUID
) -> None:
    try:
        from app.workers.tasks import trigger_automations

        trigger_automations.delay(str(org_id), event, entity_type, str(entity_id))
    except Exception as exc:  # pragma: no cover - broker optional in tests
        logger.debug("events.automation_enqueue_skipped", error=str(exc))
