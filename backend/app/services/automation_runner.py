"""Synchronous automation workflow engine executed by Celery workers.

These functions run inside ``app.workers.db.worker_session`` (a synchronous
SQLAlchemy ``Session``). They are intentionally defensive: a single failing
action is recorded but never aborts the whole run, and an unresolvable entity or
trigger simply results in no work.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.automation import Webhook, WebhookDelivery, Workflow, WorkflowRun
from app.models.collab import EntityTag, Notification
from app.models.crm import Activity, Company, Contact, Lead, Opportunity
from app.models.enums import (
    NotificationType,
    WorkflowActionType,
    WorkflowRunStatus,
    WorkflowTrigger,
)

logger = get_logger("automation")

# Map the automation ``entity_type`` string to its ORM model.
_ENTITY_MODELS: dict[str, type] = {
    "lead": Lead,
    "contact": Contact,
    "company": Company,
    "opportunity": Opportunity,
    "activity": Activity,
}


def _as_uuid(value: Any) -> uuid.UUID | None:
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


def _triggers_for_event(event: str) -> set[str]:
    """Resolve which ``WorkflowTrigger`` values a raw event string satisfies.

    Accepts both native trigger values (e.g. ``record_created``) and webhook-style
    event names (e.g. ``lead.created`` / ``opportunity.stage_changed``).
    """
    triggers: set[str] = set()
    valid = {t.value for t in WorkflowTrigger}
    if event in valid:
        triggers.add(event)
    if "." in event:
        action = event.split(".", 1)[1]
        if action.endswith("created"):
            triggers.add(WorkflowTrigger.RECORD_CREATED.value)
        elif action.endswith("updated"):
            triggers.add(WorkflowTrigger.RECORD_UPDATED.value)
        if "stage" in action:
            triggers.add(WorkflowTrigger.STAGE_CHANGED.value)
        if "field" in action:
            triggers.add(WorkflowTrigger.FIELD_CHANGED.value)
    return triggers


def _normalize(value: Any) -> Any:
    """Reduce enums to their underlying value for comparison."""
    return value.value if hasattr(value, "value") else value


def _evaluate_condition(operator: str, actual: Any, expected: Any) -> bool:
    actual = _normalize(actual)
    try:
        if operator == "eq":
            return actual == expected or str(actual) == str(expected)
        if operator == "ne":
            return not (actual == expected or str(actual) == str(expected))
        if operator == "gt":
            return actual is not None and actual > expected
        if operator == "lt":
            return actual is not None and actual < expected
        if operator == "contains":
            if actual is None:
                return False
            return str(expected).lower() in str(actual).lower()
        if operator == "in":
            return actual in expected if isinstance(expected, list | tuple | set) else False
    except TypeError:
        return False
    return False


def _conditions_pass(conditions: list, entity: Any) -> bool:
    """Evaluate the AND-combined condition list against an entity."""
    if not conditions:
        return True
    for cond in conditions:
        if not isinstance(cond, dict):
            continue
        field = cond.get("field")
        operator = cond.get("operator", "eq")
        expected = cond.get("value")
        if not field or not hasattr(entity, field):
            return False
        if not _evaluate_condition(operator, getattr(entity, field), expected):
            return False
    return True


def _load_entity(db: Session, entity_type: str, entity_id: uuid.UUID | None) -> Any:
    model = _ENTITY_MODELS.get(entity_type)
    if model is None or entity_id is None:
        return None
    return db.get(model, entity_id)


def run_matching_workflows(
    db: Session,
    org_id: uuid.UUID | str,
    event: str,
    entity_type: str,
    entity_id: uuid.UUID | str,
) -> int:
    """Find and execute active workflows matching an emitted event.

    Returns the number of workflows that were triggered (conditions passed and
    execution attempted).
    """
    org_uuid = _as_uuid(org_id)
    entity_uuid = _as_uuid(entity_id)
    triggers = _triggers_for_event(event)
    if org_uuid is None or not triggers:
        return 0

    stmt = select(Workflow).where(
        Workflow.organization_id == org_uuid,
        Workflow.entity_type == entity_type,
        Workflow.is_active.is_(True),
        Workflow.deleted_at.is_(None),
    )
    workflows = list(db.execute(stmt).scalars().all())

    entity = _load_entity(db, entity_type, entity_uuid)
    triggered = 0
    for wf in workflows:
        if str(wf.trigger) not in triggers:
            continue
        if entity is not None and not _conditions_pass(wf.conditions, entity):
            continue
        try:
            execute_workflow(db, wf, entity_uuid)
            triggered += 1
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("automation.workflow_failed", workflow_id=str(wf.id), error=str(exc))
    return triggered


def execute_workflow(
    db: Session, workflow: Workflow, entity_id: uuid.UUID | str | None
) -> WorkflowRun:
    """Execute every action in a workflow, recording a ``WorkflowRun``.

    Each action is isolated in a try/except so one failure never aborts the run.
    """
    entity_uuid = _as_uuid(entity_id)
    run = WorkflowRun(
        organization_id=workflow.organization_id,
        workflow_id=workflow.id,
        entity_type=workflow.entity_type,
        entity_id=entity_uuid or uuid.UUID(int=0),
        status=WorkflowRunStatus.RUNNING,
        log=[],
    )
    db.add(run)
    db.flush()

    entity = _load_entity(db, workflow.entity_type, entity_uuid)
    log: list[dict] = []
    had_error = False

    for index, action in enumerate(workflow.actions or []):
        if not isinstance(action, dict):
            continue
        action_type = str(action.get("type", ""))
        config = action.get("config") or {}
        try:
            detail = _run_action(db, workflow, entity, action_type, config)
            log.append({"step": index, "action": action_type, "status": "ok", "detail": detail})
        except Exception as exc:
            had_error = True
            log.append(
                {"step": index, "action": action_type, "status": "error", "detail": str(exc)}
            )
            logger.warning(
                "automation.action_failed",
                workflow_id=str(workflow.id),
                action=action_type,
                error=str(exc),
            )

    run.log = log
    run.status = WorkflowRunStatus.FAILED if had_error else WorkflowRunStatus.SUCCESS
    if had_error:
        run.error = "One or more actions failed; see log."
    run.finished_at = datetime.now(UTC)
    workflow.run_count = (workflow.run_count or 0) + 1
    workflow.last_run_at = run.finished_at
    db.flush()
    return run


def _run_action(
    db: Session, workflow: Workflow, entity: Any, action_type: str, config: dict
) -> str:
    """Execute a single action; return a short human-readable detail string."""
    if action_type == WorkflowActionType.CREATE_NOTIFICATION.value:
        return _act_create_notification(db, workflow, entity, config)
    if action_type == WorkflowActionType.ASSIGN_USER.value:
        return _act_assign_user(db, entity, config)
    if action_type == WorkflowActionType.UPDATE_FIELD.value:
        return _act_update_field(db, entity, config)
    if action_type == WorkflowActionType.UPDATE_STAGE.value:
        return _act_update_stage(db, entity, config)
    if action_type == WorkflowActionType.ADD_TAG.value:
        return _act_add_tag(db, workflow, entity, config)
    if action_type == WorkflowActionType.SEND_EMAIL.value:
        return _act_send_email(config)
    if action_type == WorkflowActionType.CALL_WEBHOOK.value:
        return _act_call_webhook(db, config)
    if action_type == WorkflowActionType.DELAY.value:
        return f"delay skipped ({config.get('delay_minutes', 0)}m)"
    if action_type == WorkflowActionType.CREATE_ACTIVITY.value:
        return _act_create_activity(db, workflow, entity, config)
    raise ValueError(f"Unsupported action type: {action_type!r}")


def _resolve_owner(entity: Any, config: dict) -> uuid.UUID | None:
    target = _as_uuid(config.get("user_id"))
    if target is not None:
        return target
    return getattr(entity, "owner_id", None) if entity is not None else None


def _act_create_notification(db: Session, workflow: Workflow, entity: Any, config: dict) -> str:
    user_id = _resolve_owner(entity, config)
    if user_id is None:
        raise ValueError("No target user for notification (no owner and no user_id)")
    try:
        ntype = NotificationType(str(config.get("notification_type", "workflow")))
    except ValueError:
        ntype = NotificationType.WORKFLOW
    notification = Notification(
        organization_id=workflow.organization_id,
        user_id=user_id,
        type=ntype,
        title=str(config.get("title") or workflow.name),
        body=config.get("body"),
        link=config.get("link"),
        meta={"workflow_id": str(workflow.id)},
    )
    db.add(notification)
    db.flush()
    return f"notification {notification.id} for user {user_id}"


def _act_assign_user(db: Session, entity: Any, config: dict) -> str:
    if entity is None:
        raise ValueError("No entity to assign")
    user_id = _as_uuid(config.get("user_id"))
    if user_id is None:
        raise ValueError("assign_user requires config.user_id")
    if not hasattr(entity, "owner_id"):
        raise ValueError("Entity is not ownable")
    entity.owner_id = user_id
    db.flush()
    return f"assigned owner {user_id}"


def _act_update_field(db: Session, entity: Any, config: dict) -> str:
    if entity is None:
        raise ValueError("No entity to update")
    field = config.get("field")
    if not field or not hasattr(entity, field):
        raise ValueError(f"Unknown field {field!r}")
    setattr(entity, field, config.get("value"))
    db.flush()
    return f"set {field}={config.get('value')!r}"


def _act_update_stage(db: Session, entity: Any, config: dict) -> str:
    if entity is None or not hasattr(entity, "stage_id"):
        raise ValueError("update_stage requires an opportunity entity")
    stage_id = _as_uuid(config.get("stage_id"))
    if stage_id is None:
        raise ValueError("update_stage requires config.stage_id")
    entity.stage_id = stage_id
    db.flush()
    return f"moved to stage {stage_id}"


def _act_add_tag(db: Session, workflow: Workflow, entity: Any, config: dict) -> str:
    if entity is None:
        raise ValueError("No entity to tag")
    tag_id = _as_uuid(config.get("tag_id"))
    if tag_id is None:
        raise ValueError("add_tag requires config.tag_id")
    existing = db.execute(
        select(EntityTag).where(
            EntityTag.tag_id == tag_id,
            EntityTag.entity_type == workflow.entity_type,
            EntityTag.entity_id == entity.id,
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            EntityTag(
                organization_id=workflow.organization_id,
                tag_id=tag_id,
                entity_type=workflow.entity_type,
                entity_id=entity.id,
            )
        )
        db.flush()
    return f"tagged with {tag_id}"


def _act_send_email(config: dict) -> str:
    from app.utils.email import send_email

    to = config.get("to")
    if not to:
        raise ValueError("send_email requires config.to")
    ok = send_email(
        to=to,
        subject=str(config.get("subject", "Notification from Aurora CRM")),
        html=str(config.get("html") or config.get("body") or ""),
    )
    return f"email to {to} ({'sent' if ok else 'failed'})"


def _act_call_webhook(db: Session, config: dict) -> str:
    payload = config.get("payload") or {}
    webhook_id = _as_uuid(config.get("webhook_id"))
    if webhook_id is not None:
        webhook = db.get(Webhook, webhook_id)
        if webhook is None:
            raise ValueError(f"Webhook {webhook_id} not found")
        delivery = WebhookDelivery(
            webhook_id=webhook.id, event="workflow.call_webhook", payload=payload
        )
        db.add(delivery)
        db.flush()
        _post_inline(webhook.target_url, payload, delivery)
        db.flush()
        return f"webhook delivery {delivery.id} -> {delivery.status_code}"

    url = config.get("url")
    if not url:
        raise ValueError("call_webhook requires config.url or config.webhook_id")
    status_code = _post_inline(url, payload, None)
    return f"posted to {url} -> {status_code}"


def _post_inline(url: str, payload: dict, delivery: WebhookDelivery | None) -> int | None:
    import json

    import httpx

    try:
        resp = httpx.post(
            url,
            content=json.dumps(payload, default=str),
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        if delivery is not None:
            delivery.attempts += 1
            delivery.status_code = resp.status_code
            delivery.response_body = resp.text[:2000]
            delivery.success = 200 <= resp.status_code < 300
        return resp.status_code
    except Exception as exc:  # pragma: no cover - network dependent
        if delivery is not None:
            delivery.attempts += 1
            delivery.success = False
            delivery.response_body = str(exc)[:2000]
        logger.warning("automation.webhook_post_failed", url=url, error=str(exc))
        return None


def _act_create_activity(db: Session, workflow: Workflow, entity: Any, config: dict) -> str:
    from app.models.enums import ActivityType

    try:
        atype = ActivityType(str(config.get("activity_type", "task")))
    except ValueError:
        atype = ActivityType.TASK
    activity = Activity(
        organization_id=workflow.organization_id,
        owner_id=_resolve_owner(entity, config),
        type=atype,
        subject=str(config.get("subject") or workflow.name),
        notes=config.get("notes"),
        related_type=workflow.entity_type if entity is not None else None,
        related_id=entity.id if entity is not None else None,
    )
    db.add(activity)
    db.flush()
    return f"activity {activity.id}"
