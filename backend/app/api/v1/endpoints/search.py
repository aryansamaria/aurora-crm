"""Global cross-entity search and saved-filter management."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Query, status
from sqlalchemy import or_, select

from app.api.deps import DbSession, OrgAuth
from app.core.exceptions import NotFoundError
from app.models.collab import SavedFilter
from app.models.crm import Company, Contact, Lead, Opportunity
from app.schemas.automation import (
    GlobalSearchResult,
    SavedFilterCreate,
    SavedFilterOut,
    SavedFilterUpdate,
    SearchHit,
)
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/search", tags=["search"])

_LIMIT = 5


@router.get("", response_model=GlobalSearchResult)
async def global_search(
    ctx: OrgAuth, db: DbSession, q: str = Query(..., min_length=1)
) -> GlobalSearchResult:
    pattern = f"%{q.strip()}%"
    org = ctx.organization_id

    async def _run(model, conditions):
        stmt = (
            select(model)
            .where(
                model.organization_id == org,
                model.deleted_at.is_(None),
                or_(*conditions),
            )
            .limit(_LIMIT)
        )
        return list((await db.execute(stmt)).scalars())

    leads = await _run(
        Lead,
        [
            Lead.title.ilike(pattern),
            Lead.first_name.ilike(pattern),
            Lead.last_name.ilike(pattern),
            Lead.email.ilike(pattern),
            Lead.company_name.ilike(pattern),
        ],
    )
    contacts = await _run(
        Contact,
        [
            Contact.first_name.ilike(pattern),
            Contact.last_name.ilike(pattern),
            Contact.email.ilike(pattern),
        ],
    )
    companies = await _run(Company, [Company.name.ilike(pattern), Company.domain.ilike(pattern)])
    opportunities = await _run(Opportunity, [Opportunity.name.ilike(pattern)])

    return GlobalSearchResult(
        leads=[SearchHit(id=x.id, label=x.title) for x in leads],
        contacts=[
            SearchHit(id=x.id, label=(x.full_name or x.email or "Contact")) for x in contacts
        ],
        companies=[SearchHit(id=x.id, label=x.name) for x in companies],
        opportunities=[SearchHit(id=x.id, label=x.name) for x in opportunities],
    )


@router.get("/saved-filters", response_model=list[SavedFilterOut])
async def list_saved_filters(
    ctx: OrgAuth, db: DbSession, entity_type: str | None = Query(None)
) -> list[SavedFilterOut]:
    stmt = select(SavedFilter).where(
        SavedFilter.organization_id == ctx.organization_id,
        SavedFilter.deleted_at.is_(None),
        or_(SavedFilter.owner_id == ctx.user.id, SavedFilter.is_shared.is_(True)),
    )
    if entity_type:
        stmt = stmt.where(SavedFilter.entity_type == entity_type)
    stmt = stmt.order_by(SavedFilter.name)
    return [SavedFilterOut.model_validate(f) for f in (await db.execute(stmt)).scalars()]


@router.post("/saved-filters", response_model=SavedFilterOut, status_code=status.HTTP_201_CREATED)
async def create_saved_filter(
    payload: SavedFilterCreate, ctx: OrgAuth, db: DbSession
) -> SavedFilterOut:
    flt = SavedFilter(
        organization_id=ctx.organization_id,
        owner_id=ctx.user.id,
        created_by_id=ctx.user.id,
        **payload.model_dump(),
    )
    db.add(flt)
    await db.flush()
    await db.refresh(flt)
    return SavedFilterOut.model_validate(flt)


async def _get_filter(db: DbSession, org_id: uuid.UUID, filter_id: uuid.UUID) -> SavedFilter:
    stmt = select(SavedFilter).where(
        SavedFilter.id == filter_id,
        SavedFilter.organization_id == org_id,
        SavedFilter.deleted_at.is_(None),
    )
    flt = (await db.execute(stmt)).scalar_one_or_none()
    if flt is None:
        raise NotFoundError("Saved filter not found")
    return flt


@router.patch("/saved-filters/{filter_id}", response_model=SavedFilterOut)
async def update_saved_filter(
    filter_id: uuid.UUID, payload: SavedFilterUpdate, ctx: OrgAuth, db: DbSession
) -> SavedFilterOut:
    flt = await _get_filter(db, ctx.organization_id, filter_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(flt, key, value)
    await db.flush()
    await db.refresh(flt)
    return SavedFilterOut.model_validate(flt)


@router.delete("/saved-filters/{filter_id}", response_model=MessageResponse)
async def delete_saved_filter(filter_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    flt = await _get_filter(db, ctx.organization_id, filter_id)
    flt.deleted_at = datetime.now(UTC)
    await db.flush()
    return MessageResponse(message="Saved filter deleted")
