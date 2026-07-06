"""Tag management and polymorphic tag assignment."""

from __future__ import annotations

import uuid
from datetime import UTC

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import ConflictError, NotFoundError
from app.models.collab import EntityTag, Tag
from app.schemas.common import MessageResponse
from app.schemas.crm import TagAssign, TagCreate, TagOut, TagUpdate

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=list[TagOut], dependencies=[require_permissions("contacts:read")])
async def list_tags(ctx: OrgAuth, db: DbSession) -> list[TagOut]:
    stmt = (
        select(Tag)
        .where(Tag.organization_id == ctx.organization_id, Tag.deleted_at.is_(None))
        .order_by(Tag.name)
    )
    return [TagOut.model_validate(t) for t in (await db.execute(stmt)).scalars()]


@router.post(
    "",
    response_model=TagOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("contacts:write")],
)
async def create_tag(payload: TagCreate, ctx: OrgAuth, db: DbSession) -> TagOut:
    existing = await db.scalar(
        select(Tag).where(
            Tag.organization_id == ctx.organization_id,
            Tag.name == payload.name,
            Tag.deleted_at.is_(None),
        )
    )
    if existing:
        raise ConflictError("A tag with this name already exists")
    tag = Tag(organization_id=ctx.organization_id, name=payload.name, color=payload.color)
    db.add(tag)
    await db.flush()
    await db.refresh(tag)
    return TagOut.model_validate(tag)


@router.patch(
    "/{tag_id}", response_model=TagOut, dependencies=[require_permissions("contacts:write")]
)
async def update_tag(tag_id: uuid.UUID, payload: TagUpdate, ctx: OrgAuth, db: DbSession) -> TagOut:
    tag = await db.get(Tag, tag_id)
    if tag is None or tag.organization_id != ctx.organization_id or tag.deleted_at is not None:
        raise NotFoundError("Tag not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(tag, k, v)
    await db.flush()
    await db.refresh(tag)
    return TagOut.model_validate(tag)


@router.delete(
    "/{tag_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("contacts:write")],
)
async def delete_tag(tag_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    from datetime import datetime

    tag = await db.get(Tag, tag_id)
    if tag is None or tag.organization_id != ctx.organization_id or tag.deleted_at is not None:
        raise NotFoundError("Tag not found")
    tag.deleted_at = datetime.now(UTC)
    await db.execute(EntityTag.__table__.delete().where(EntityTag.tag_id == tag_id))
    await db.flush()
    return MessageResponse(message="Tag deleted")


@router.post(
    "/assign",
    response_model=MessageResponse,
    dependencies=[require_permissions("contacts:write")],
)
async def assign_tag(payload: TagAssign, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    tag = await db.get(Tag, payload.tag_id)
    if tag is None or tag.organization_id != ctx.organization_id:
        raise NotFoundError("Tag not found")
    existing = await db.scalar(
        select(EntityTag).where(
            EntityTag.tag_id == payload.tag_id,
            EntityTag.entity_type == payload.entity_type,
            EntityTag.entity_id == payload.entity_id,
        )
    )
    if existing is None:
        db.add(
            EntityTag(
                organization_id=ctx.organization_id,
                tag_id=payload.tag_id,
                entity_type=payload.entity_type,
                entity_id=payload.entity_id,
            )
        )
        await db.flush()
    return MessageResponse(message="Tag assigned")


@router.post(
    "/unassign",
    response_model=MessageResponse,
    dependencies=[require_permissions("contacts:write")],
)
async def unassign_tag(payload: TagAssign, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    await db.execute(
        EntityTag.__table__.delete().where(
            EntityTag.organization_id == ctx.organization_id,
            EntityTag.tag_id == payload.tag_id,
            EntityTag.entity_type == payload.entity_type,
            EntityTag.entity_id == payload.entity_id,
        )
    )
    await db.flush()
    return MessageResponse(message="Tag removed")


@router.get(
    "/for-entity",
    response_model=list[TagOut],
    dependencies=[require_permissions("contacts:read")],
)
async def tags_for_entity(
    ctx: OrgAuth,
    db: DbSession,
    entity_type: str = Query(...),
    entity_id: uuid.UUID = Query(...),
) -> list[TagOut]:
    stmt = (
        select(Tag)
        .join(EntityTag, EntityTag.tag_id == Tag.id)
        .where(
            EntityTag.organization_id == ctx.organization_id,
            EntityTag.entity_type == entity_type,
            EntityTag.entity_id == entity_id,
            Tag.deleted_at.is_(None),
        )
        .order_by(Tag.name)
    )
    return [TagOut.model_validate(t) for t in (await db.execute(stmt)).scalars()]
