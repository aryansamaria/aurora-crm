"""In-app notification endpoints for the current user within the active org."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update

from app.api.deps import DbSession, OrgAuth
from app.core.exceptions import NotFoundError
from app.models.collab import Notification
from app.schemas.automation import NotificationOut, UnreadCountOut
from app.schemas.common import MessageResponse, Page, PaginationParams

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationOut])
async def list_notifications(
    ctx: OrgAuth,
    db: DbSession,
    params: PaginationParams = Depends(),
    is_read: bool | None = Query(None),
) -> Page[NotificationOut]:
    base = select(Notification).where(
        Notification.organization_id == ctx.organization_id,
        Notification.user_id == ctx.user.id,
    )
    if is_read is not None:
        base = base.where(Notification.is_read.is_(is_read))
    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    stmt = (
        base.order_by(Notification.created_at.desc())
        .offset((params.page - 1) * params.page_size)
        .limit(params.page_size)
    )
    items = [NotificationOut.model_validate(n) for n in (await db.execute(stmt)).scalars()]
    return Page.build(items, int(total), params.page, params.page_size)


@router.get("/unread-count", response_model=UnreadCountOut)
async def unread_count(ctx: OrgAuth, db: DbSession) -> UnreadCountOut:
    stmt = select(func.count()).where(
        Notification.organization_id == ctx.organization_id,
        Notification.user_id == ctx.user.id,
        Notification.is_read.is_(False),
    )
    return UnreadCountOut(unread=int((await db.execute(stmt)).scalar_one()))


@router.post("/{notification_id}/read", response_model=NotificationOut)
async def mark_read(notification_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> NotificationOut:
    stmt = select(Notification).where(
        Notification.id == notification_id,
        Notification.organization_id == ctx.organization_id,
        Notification.user_id == ctx.user.id,
    )
    notification = (await db.execute(stmt)).scalar_one_or_none()
    if notification is None:
        raise NotFoundError("Notification not found")
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        await db.flush()
    await db.refresh(notification)
    return NotificationOut.model_validate(notification)


@router.post("/read-all", response_model=MessageResponse)
async def mark_all_read(ctx: OrgAuth, db: DbSession) -> MessageResponse:
    await db.execute(
        update(Notification)
        .where(
            Notification.organization_id == ctx.organization_id,
            Notification.user_id == ctx.user.id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=datetime.now(UTC))
    )
    await db.flush()
    return MessageResponse(message="All notifications marked as read")
