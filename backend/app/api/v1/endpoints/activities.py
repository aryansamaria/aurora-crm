"""Activity endpoints: CRUD plus complete and calendar/agenda views."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import Query
from sqlalchemy import select

from app.api.crud_factory import build_crud_router
from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.crm import Activity
from app.models.enums import ActivityStatus
from app.schemas.crm import ActivityCreate, ActivityOut, ActivityUpdate

router = build_crud_router(
    prefix="/activities",
    tags=["activities"],
    model=Activity,
    out_schema=ActivityOut,
    create_schema=ActivityCreate,
    update_schema=ActivityUpdate,
    read_perm="activities:read",
    write_perm="activities:write",
    delete_perm="activities:write",
    searchable_fields=("subject", "notes", "location"),
    sortable_fields=("due_at", "created_at", "updated_at"),
    filter_fields=(
        "type",
        "status",
        "priority",
        "owner_id",
        "contact_id",
        "opportunity_id",
        "related_type",
        "related_id",
    ),
    default_sort="due_at",
)


@router.post(
    "/{activity_id}/complete",
    response_model=ActivityOut,
    dependencies=[require_permissions("activities:write")],
)
async def complete_activity(activity_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> ActivityOut:
    act = await db.get(Activity, activity_id)
    if act is None or act.organization_id != ctx.organization_id or act.deleted_at is not None:
        raise NotFoundError("Activity not found")
    act.status = ActivityStatus.DONE
    act.completed_at = datetime.now(UTC)
    await db.flush()
    await db.refresh(act)
    return ActivityOut.model_validate(act)


@router.get(
    "/views/agenda",
    response_model=list[ActivityOut],
    dependencies=[require_permissions("activities:read")],
)
async def agenda(
    ctx: OrgAuth,
    db: DbSession,
    start: datetime = Query(...),
    end: datetime = Query(...),
    mine: bool = Query(True),
) -> list[ActivityOut]:
    conditions = [
        Activity.organization_id == ctx.organization_id,
        Activity.deleted_at.is_(None),
        Activity.due_at >= start,
        Activity.due_at <= end,
    ]
    if mine:
        conditions.append(Activity.owner_id == ctx.user.id)
    stmt = select(Activity).where(*conditions).order_by(Activity.due_at)
    rows = (await db.execute(stmt)).scalars().all()
    return [ActivityOut.model_validate(r) for r in rows]
