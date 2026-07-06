"""Sales order endpoints: CRUD with nested line items plus confirm/convert."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.enums import AuditAction
from app.models.sales import SalesOrder
from app.repositories.base import BaseRepository
from app.schemas.common import MessageResponse, Page, PaginationParams
from app.schemas.sales import (
    InvoiceOut,
    SalesOrderCreate,
    SalesOrderOut,
    SalesOrderUpdate,
)
from app.services.audit import AuditService
from app.services.sales import SalesService

router = APIRouter(prefix="/orders", tags=["orders"])


class _OrderRepo(BaseRepository):
    model = SalesOrder
    searchable_fields = ("number",)
    sortable_fields = ("number", "grand_total", "order_date", "created_at", "updated_at")
    default_sort = "-created_at"


@router.get(
    "", response_model=Page[SalesOrderOut], dependencies=[require_permissions("orders:write")]
)
async def list_orders(
    request: Request,
    ctx: OrgAuth,
    db: DbSession,
    params: PaginationParams = Depends(),
) -> Any:
    filters: dict[str, Any] = {}
    for field in ("status", "quote_id", "contact_id", "company_id", "owner_id"):
        raw = request.query_params.get(field)
        if raw is not None:
            filters[field] = raw
    items, total = await _OrderRepo(db).list(
        org_id=ctx.organization_id,
        page=params.page,
        page_size=params.page_size,
        sort=params.sort,
        search=params.search,
        filters=filters,
    )
    return Page.build(
        [SalesOrderOut.model_validate(i) for i in items], total, params.page, params.page_size
    )


@router.post(
    "",
    response_model=SalesOrderOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("orders:write")],
)
async def create_order(payload: SalesOrderCreate, ctx: OrgAuth, db: DbSession) -> SalesOrderOut:
    order = await SalesService(db).create_order(ctx.organization_id, ctx.user.id, payload)
    await AuditService(db).record(
        action=AuditAction.CREATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="order",
        entity_id=order.id,
        summary=f"Created order {order.number}",
    )
    return SalesOrderOut.model_validate(order)


@router.get(
    "/{order_id}", response_model=SalesOrderOut, dependencies=[require_permissions("orders:write")]
)
async def get_order(order_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> SalesOrderOut:
    order = await SalesService(db).get_order(ctx.organization_id, order_id)
    return SalesOrderOut.model_validate(order)


@router.patch(
    "/{order_id}", response_model=SalesOrderOut, dependencies=[require_permissions("orders:write")]
)
async def update_order(
    order_id: uuid.UUID, payload: SalesOrderUpdate, ctx: OrgAuth, db: DbSession
) -> SalesOrderOut:
    svc = SalesService(db)
    order = await svc.get_order(ctx.organization_id, order_id)
    order = await svc.update_order(order, payload)
    await AuditService(db).record(
        action=AuditAction.UPDATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="order",
        entity_id=order.id,
        summary=f"Updated order {order.number}",
    )
    return SalesOrderOut.model_validate(order)


@router.delete(
    "/{order_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("orders:write")],
)
async def delete_order(order_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    repo = _OrderRepo(db)
    order = await repo.get(order_id, org_id=ctx.organization_id)
    if order is None:
        raise NotFoundError("Sales order not found")
    await repo.soft_delete(order)
    await AuditService(db).record(
        action=AuditAction.DELETE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="order",
        entity_id=order_id,
        summary="Deleted order",
    )
    return MessageResponse(message="Sales order deleted")


@router.post(
    "/{order_id}/confirm",
    response_model=SalesOrderOut,
    dependencies=[require_permissions("orders:write")],
)
async def confirm_order(order_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> SalesOrderOut:
    svc = SalesService(db)
    order = await svc.get_order(ctx.organization_id, order_id)
    order = await svc.confirm_order(order)
    return SalesOrderOut.model_validate(order)


@router.post(
    "/{order_id}/convert-to-invoice",
    response_model=InvoiceOut,
    status_code=201,
    dependencies=[require_permissions("invoices:write")],
)
async def convert_to_invoice(order_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> InvoiceOut:
    svc = SalesService(db)
    order = await svc.get_order(ctx.organization_id, order_id)
    invoice = await svc.convert_order_to_invoice(order, ctx.user.id)
    await AuditService(db).record(
        action=AuditAction.CREATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="invoice",
        entity_id=invoice.id,
        summary=f"Converted order {order.number} to invoice {invoice.number}",
    )
    return InvoiceOut.model_validate(invoice)
