"""Quote endpoints: CRUD with nested line items plus send/accept/decline/convert."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.enums import AuditAction
from app.models.sales import Quote
from app.repositories.base import BaseRepository
from app.schemas.common import MessageResponse, Page, PaginationParams
from app.schemas.sales import (
    QuoteCreate,
    QuoteOut,
    QuoteUpdate,
    SalesOrderOut,
)
from app.services.audit import AuditService
from app.services.sales import SalesService

router = APIRouter(prefix="/quotes", tags=["quotes"])


class _QuoteRepo(BaseRepository):
    model = Quote
    searchable_fields = ("number", "title")
    sortable_fields = ("number", "title", "grand_total", "created_at", "updated_at")
    default_sort = "-created_at"


@router.get("", response_model=Page[QuoteOut], dependencies=[require_permissions("quotes:read")])
async def list_quotes(
    request: Request,
    ctx: OrgAuth,
    db: DbSession,
    params: PaginationParams = Depends(),
) -> Any:
    filters: dict[str, Any] = {}
    for field in ("status", "opportunity_id", "contact_id", "company_id", "owner_id"):
        raw = request.query_params.get(field)
        if raw is not None:
            filters[field] = raw
    items, total = await _QuoteRepo(db).list(
        org_id=ctx.organization_id,
        page=params.page,
        page_size=params.page_size,
        sort=params.sort,
        search=params.search,
        filters=filters,
    )
    return Page.build(
        [QuoteOut.model_validate(i) for i in items], total, params.page, params.page_size
    )


@router.post(
    "",
    response_model=QuoteOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("quotes:write")],
)
async def create_quote(payload: QuoteCreate, ctx: OrgAuth, db: DbSession) -> QuoteOut:
    quote = await SalesService(db).create_quote(ctx.organization_id, ctx.user.id, payload)
    await AuditService(db).record(
        action=AuditAction.CREATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="quote",
        entity_id=quote.id,
        summary=f"Created quote {quote.number}",
    )
    return QuoteOut.model_validate(quote)


@router.get(
    "/{quote_id}", response_model=QuoteOut, dependencies=[require_permissions("quotes:read")]
)
async def get_quote(quote_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> QuoteOut:
    quote = await SalesService(db).get_quote(ctx.organization_id, quote_id)
    return QuoteOut.model_validate(quote)


@router.patch(
    "/{quote_id}", response_model=QuoteOut, dependencies=[require_permissions("quotes:write")]
)
async def update_quote(
    quote_id: uuid.UUID, payload: QuoteUpdate, ctx: OrgAuth, db: DbSession
) -> QuoteOut:
    svc = SalesService(db)
    quote = await svc.get_quote(ctx.organization_id, quote_id)
    quote = await svc.update_quote(quote, payload)
    await AuditService(db).record(
        action=AuditAction.UPDATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="quote",
        entity_id=quote.id,
        summary=f"Updated quote {quote.number}",
    )
    return QuoteOut.model_validate(quote)


@router.delete(
    "/{quote_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("quotes:write")],
)
async def delete_quote(quote_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    repo = _QuoteRepo(db)
    quote = await repo.get(quote_id, org_id=ctx.organization_id)
    if quote is None:
        raise NotFoundError("Quote not found")
    await repo.soft_delete(quote)
    await AuditService(db).record(
        action=AuditAction.DELETE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="quote",
        entity_id=quote_id,
        summary="Deleted quote",
    )
    return MessageResponse(message="Quote deleted")


@router.post(
    "/{quote_id}/send",
    response_model=QuoteOut,
    dependencies=[require_permissions("quotes:write")],
)
async def send_quote(quote_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> QuoteOut:
    svc = SalesService(db)
    quote = await svc.get_quote(ctx.organization_id, quote_id)
    quote = await svc.send_quote(quote)
    return QuoteOut.model_validate(quote)


@router.post(
    "/{quote_id}/accept",
    response_model=QuoteOut,
    dependencies=[require_permissions("quotes:write")],
)
async def accept_quote(quote_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> QuoteOut:
    svc = SalesService(db)
    quote = await svc.get_quote(ctx.organization_id, quote_id)
    quote = await svc.accept_quote(quote)
    return QuoteOut.model_validate(quote)


@router.post(
    "/{quote_id}/decline",
    response_model=QuoteOut,
    dependencies=[require_permissions("quotes:write")],
)
async def decline_quote(quote_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> QuoteOut:
    svc = SalesService(db)
    quote = await svc.get_quote(ctx.organization_id, quote_id)
    quote = await svc.decline_quote(quote)
    return QuoteOut.model_validate(quote)


@router.post(
    "/{quote_id}/convert-to-order",
    response_model=SalesOrderOut,
    status_code=201,
    dependencies=[require_permissions("orders:write")],
)
async def convert_to_order(quote_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> SalesOrderOut:
    svc = SalesService(db)
    quote = await svc.get_quote(ctx.organization_id, quote_id)
    order = await svc.convert_quote_to_order(quote, ctx.user.id)
    await AuditService(db).record(
        action=AuditAction.CREATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="order",
        entity_id=order.id,
        summary=f"Converted quote {quote.number} to order {order.number}",
    )
    return SalesOrderOut.model_validate(order)
