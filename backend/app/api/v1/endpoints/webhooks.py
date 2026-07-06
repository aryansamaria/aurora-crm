"""Webhook endpoints: CRUD (server-generated secret), deliveries, and ping."""

import secrets
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.automation import Webhook, WebhookDelivery
from app.models.enums import AuditAction
from app.schemas.automation import (
    WebhookCreate,
    WebhookCreateOut,
    WebhookDeliveryOut,
    WebhookOut,
    WebhookUpdate,
)
from app.schemas.common import MessageResponse, Page, PaginationParams
from app.services.audit import AuditService

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


async def _get_webhook(db: DbSession, org_id: uuid.UUID, webhook_id: uuid.UUID) -> Webhook:
    stmt = select(Webhook).where(
        Webhook.id == webhook_id,
        Webhook.organization_id == org_id,
        Webhook.deleted_at.is_(None),
    )
    hook = (await db.execute(stmt)).scalar_one_or_none()
    if hook is None:
        raise NotFoundError("Webhook not found")
    return hook


@router.get(
    "", response_model=Page[WebhookOut], dependencies=[require_permissions("webhooks:manage")]
)
async def list_webhooks(
    ctx: OrgAuth, db: DbSession, params: PaginationParams = Depends()
) -> Page[WebhookOut]:
    base = select(Webhook).where(
        Webhook.organization_id == ctx.organization_id, Webhook.deleted_at.is_(None)
    )
    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    stmt = (
        base.order_by(Webhook.created_at.desc())
        .offset((params.page - 1) * params.page_size)
        .limit(params.page_size)
    )
    items = [WebhookOut.model_validate(h) for h in (await db.execute(stmt)).scalars()]
    return Page.build(items, int(total), params.page, params.page_size)


@router.post(
    "",
    response_model=WebhookCreateOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("webhooks:manage")],
)
async def create_webhook(payload: WebhookCreate, ctx: OrgAuth, db: DbSession) -> WebhookCreateOut:
    hook = Webhook(
        organization_id=ctx.organization_id,
        name=payload.name,
        target_url=payload.target_url,
        events=payload.events,
        is_active=payload.is_active,
        secret=secrets.token_urlsafe(32),
    )
    db.add(hook)
    await db.flush()
    await db.refresh(hook)
    await AuditService(db).record(
        action=AuditAction.CREATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="webhook",
        entity_id=hook.id,
        summary="Created webhook",
    )
    return WebhookCreateOut.model_validate(hook)


@router.get(
    "/{webhook_id}",
    response_model=WebhookOut,
    dependencies=[require_permissions("webhooks:manage")],
)
async def get_webhook(webhook_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> WebhookOut:
    return WebhookOut.model_validate(await _get_webhook(db, ctx.organization_id, webhook_id))


@router.patch(
    "/{webhook_id}",
    response_model=WebhookOut,
    dependencies=[require_permissions("webhooks:manage")],
)
async def update_webhook(
    webhook_id: uuid.UUID, payload: WebhookUpdate, ctx: OrgAuth, db: DbSession
) -> WebhookOut:
    hook = await _get_webhook(db, ctx.organization_id, webhook_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(hook, key, value)
    await db.flush()
    await db.refresh(hook)
    return WebhookOut.model_validate(hook)


@router.delete(
    "/{webhook_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("webhooks:manage")],
)
async def delete_webhook(webhook_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    hook = await _get_webhook(db, ctx.organization_id, webhook_id)
    hook.deleted_at = datetime.now(UTC)
    await db.flush()
    return MessageResponse(message="Webhook deleted")


@router.get(
    "/{webhook_id}/deliveries",
    response_model=list[WebhookDeliveryOut],
    dependencies=[require_permissions("webhooks:manage")],
)
async def list_deliveries(
    webhook_id: uuid.UUID, ctx: OrgAuth, db: DbSession, limit: int = Query(25, ge=1, le=100)
) -> list[WebhookDeliveryOut]:
    await _get_webhook(db, ctx.organization_id, webhook_id)
    stmt = (
        select(WebhookDelivery)
        .where(WebhookDelivery.webhook_id == webhook_id)
        .order_by(WebhookDelivery.created_at.desc())
        .limit(limit)
    )
    return [WebhookDeliveryOut.model_validate(d) for d in (await db.execute(stmt)).scalars()]


@router.post(
    "/{webhook_id}/ping",
    response_model=WebhookDeliveryOut,
    dependencies=[require_permissions("webhooks:manage")],
)
async def ping_webhook(webhook_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> WebhookDeliveryOut:
    hook = await _get_webhook(db, ctx.organization_id, webhook_id)
    delivery = WebhookDelivery(
        webhook_id=hook.id,
        event="webhook.ping",
        payload={"event": "webhook.ping", "webhook_id": str(hook.id), "message": "ping"},
    )
    db.add(delivery)
    await db.flush()
    await db.refresh(delivery)
    # Best-effort async enqueue; broker may be unavailable in some environments.
    try:
        from app.workers.tasks import deliver_webhook

        deliver_webhook.delay(str(delivery.id))
    except Exception:  # pragma: no cover - broker optional
        pass
    return WebhookDeliveryOut.model_validate(delivery)
