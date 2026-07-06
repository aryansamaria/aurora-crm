"""Note endpoints scoped to a related entity."""

from __future__ import annotations

import uuid
from datetime import UTC

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.collab import Note
from app.schemas.common import MessageResponse
from app.schemas.crm import NoteCreate, NoteOut, NoteUpdate

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("", response_model=list[NoteOut], dependencies=[require_permissions("contacts:read")])
async def list_notes(
    ctx: OrgAuth,
    db: DbSession,
    related_type: str = Query(...),
    related_id: uuid.UUID = Query(...),
) -> list[NoteOut]:
    stmt = (
        select(Note)
        .where(
            Note.organization_id == ctx.organization_id,
            Note.related_type == related_type,
            Note.related_id == related_id,
            Note.deleted_at.is_(None),
        )
        .order_by(Note.is_pinned.desc(), Note.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [NoteOut.model_validate(r) for r in rows]


@router.post(
    "",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("contacts:write")],
)
async def create_note(payload: NoteCreate, ctx: OrgAuth, db: DbSession) -> NoteOut:
    note = Note(
        organization_id=ctx.organization_id,
        owner_id=ctx.user.id,
        created_by_id=ctx.user.id,
        body=payload.body,
        related_type=payload.related_type,
        related_id=payload.related_id,
        is_pinned=payload.is_pinned,
    )
    db.add(note)
    await db.flush()
    await db.refresh(note)
    return NoteOut.model_validate(note)


@router.patch(
    "/{note_id}", response_model=NoteOut, dependencies=[require_permissions("contacts:write")]
)
async def update_note(
    note_id: uuid.UUID, payload: NoteUpdate, ctx: OrgAuth, db: DbSession
) -> NoteOut:
    note = await db.get(Note, note_id)
    if note is None or note.organization_id != ctx.organization_id or note.deleted_at is not None:
        raise NotFoundError("Note not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(note, k, v)
    await db.flush()
    await db.refresh(note)
    return NoteOut.model_validate(note)


@router.delete(
    "/{note_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("contacts:write")],
)
async def delete_note(note_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    from datetime import datetime

    note = await db.get(Note, note_id)
    if note is None or note.organization_id != ctx.organization_id or note.deleted_at is not None:
        raise NotFoundError("Note not found")
    note.deleted_at = datetime.now(UTC)
    await db.flush()
    return MessageResponse(message="Note deleted")
