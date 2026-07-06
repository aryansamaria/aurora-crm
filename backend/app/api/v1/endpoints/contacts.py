"""Contact endpoints, including the unified activity/note timeline."""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.api.crud_factory import build_crud_router
from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.collab import Note
from app.models.crm import Activity, Contact
from app.schemas.crm import ContactCreate, ContactOut, ContactUpdate, TimelineItem

router = build_crud_router(
    prefix="/contacts",
    tags=["contacts"],
    model=Contact,
    out_schema=ContactOut,
    create_schema=ContactCreate,
    update_schema=ContactUpdate,
    read_perm="contacts:read",
    write_perm="contacts:write",
    delete_perm="contacts:delete",
    searchable_fields=("first_name", "last_name", "email", "phone", "job_title"),
    sortable_fields=("first_name", "last_name", "created_at", "updated_at"),
    filter_fields=("company_id", "owner_id", "is_primary", "country"),
)


@router.get(
    "/{contact_id}/timeline",
    response_model=list[TimelineItem],
    dependencies=[require_permissions("contacts:read")],
)
async def contact_timeline(
    contact_id: uuid.UUID, ctx: OrgAuth, db: DbSession
) -> list[TimelineItem]:
    contact = await db.get(Contact, contact_id)
    if contact is None or contact.organization_id != ctx.organization_id:
        raise NotFoundError("Contact not found")

    items: list[TimelineItem] = []

    act_stmt = select(Activity).where(
        Activity.organization_id == ctx.organization_id,
        Activity.contact_id == contact_id,
        Activity.deleted_at.is_(None),
    )
    for a in (await db.execute(act_stmt)).scalars():
        items.append(
            TimelineItem(
                kind="activity",
                id=a.id,
                timestamp=a.created_at,
                title=f"{a.type.title()}: {a.subject}",
                body=a.notes,
                meta={"status": a.status, "due_at": str(a.due_at) if a.due_at else None},
            )
        )

    note_stmt = select(Note).where(
        Note.organization_id == ctx.organization_id,
        Note.related_type == "contact",
        Note.related_id == contact_id,
        Note.deleted_at.is_(None),
    )
    for n in (await db.execute(note_stmt)).scalars():
        items.append(
            TimelineItem(kind="note", id=n.id, timestamp=n.created_at, title="Note", body=n.body)
        )

    items.sort(key=lambda i: i.timestamp, reverse=True)
    return items
