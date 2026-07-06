"""Company endpoints."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.crud_factory import build_crud_router
from app.api.deps import DbSession, OrgAuth, require_permissions
from app.models.crm import Company, Contact
from app.schemas.common import Page, PaginationParams
from app.schemas.crm import CompanyCreate, CompanyOut, CompanyUpdate, ContactOut

router = build_crud_router(
    prefix="/companies",
    tags=["companies"],
    model=Company,
    out_schema=CompanyOut,
    create_schema=CompanyCreate,
    update_schema=CompanyUpdate,
    read_perm="companies:read",
    write_perm="companies:write",
    delete_perm="companies:delete",
    searchable_fields=("name", "domain", "industry", "city"),
    sortable_fields=("name", "created_at", "updated_at", "annual_revenue"),
    filter_fields=("industry", "owner_id", "size", "country"),
)


@router.get(
    "/{company_id}/contacts",
    response_model=Page[ContactOut],
    dependencies=[require_permissions("contacts:read")],
)
async def company_contacts(
    company_id: uuid.UUID,
    ctx: OrgAuth,
    db: DbSession,
    params: PaginationParams = Depends(),
) -> Page[ContactOut]:
    from sqlalchemy import func

    conditions = [
        Contact.organization_id == ctx.organization_id,
        Contact.company_id == company_id,
        Contact.deleted_at.is_(None),
    ]
    total = await db.scalar(select(func.count()).select_from(Contact).where(*conditions))
    stmt = (
        select(Contact)
        .where(*conditions)
        .order_by(Contact.created_at.desc())
        .offset((params.page - 1) * params.page_size)
        .limit(params.page_size)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return Page.build(
        [ContactOut.model_validate(r) for r in rows], int(total or 0), params.page, params.page_size
    )
