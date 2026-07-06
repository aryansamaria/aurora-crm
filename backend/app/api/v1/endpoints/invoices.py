"""Invoice endpoints: CRUD with nested line items plus send/pay."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.enums import AuditAction
from app.models.sales import Invoice
from app.repositories.base import BaseRepository
from app.schemas.common import MessageResponse, Page, PaginationParams
from app.schemas.sales import (
    InvoiceCreate,
    InvoiceOut,
    InvoiceUpdate,
    PayInvoiceRequest,
)
from app.services.audit import AuditService
from app.services.sales import SalesService

router = APIRouter(prefix="/invoices", tags=["invoices"])


class _InvoiceRepo(BaseRepository):
    model = Invoice
    searchable_fields = ("number",)
    sortable_fields = (
        "number",
        "grand_total",
        "issue_date",
        "due_date",
        "created_at",
        "updated_at",
    )
    default_sort = "-created_at"


@router.get(
    "", response_model=Page[InvoiceOut], dependencies=[require_permissions("invoices:write")]
)
async def list_invoices(
    request: Request,
    ctx: OrgAuth,
    db: DbSession,
    params: PaginationParams = Depends(),
) -> Any:
    filters: dict[str, Any] = {}
    for field in ("status", "order_id", "contact_id", "company_id", "owner_id"):
        raw = request.query_params.get(field)
        if raw is not None:
            filters[field] = raw
    items, total = await _InvoiceRepo(db).list(
        org_id=ctx.organization_id,
        page=params.page,
        page_size=params.page_size,
        sort=params.sort,
        search=params.search,
        filters=filters,
    )
    return Page.build(
        [InvoiceOut.model_validate(i) for i in items], total, params.page, params.page_size
    )


@router.post(
    "",
    response_model=InvoiceOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("invoices:write")],
)
async def create_invoice(payload: InvoiceCreate, ctx: OrgAuth, db: DbSession) -> InvoiceOut:
    invoice = await SalesService(db).create_invoice(ctx.organization_id, ctx.user.id, payload)
    await AuditService(db).record(
        action=AuditAction.CREATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="invoice",
        entity_id=invoice.id,
        summary=f"Created invoice {invoice.number}",
    )
    return InvoiceOut.model_validate(invoice)


@router.get(
    "/{invoice_id}",
    response_model=InvoiceOut,
    dependencies=[require_permissions("invoices:write")],
)
async def get_invoice(invoice_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> InvoiceOut:
    invoice = await SalesService(db).get_invoice(ctx.organization_id, invoice_id)
    return InvoiceOut.model_validate(invoice)


@router.patch(
    "/{invoice_id}",
    response_model=InvoiceOut,
    dependencies=[require_permissions("invoices:write")],
)
async def update_invoice(
    invoice_id: uuid.UUID, payload: InvoiceUpdate, ctx: OrgAuth, db: DbSession
) -> InvoiceOut:
    svc = SalesService(db)
    invoice = await svc.get_invoice(ctx.organization_id, invoice_id)
    invoice = await svc.update_invoice(invoice, payload)
    await AuditService(db).record(
        action=AuditAction.UPDATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="invoice",
        entity_id=invoice.id,
        summary=f"Updated invoice {invoice.number}",
    )
    return InvoiceOut.model_validate(invoice)


@router.delete(
    "/{invoice_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("invoices:write")],
)
async def delete_invoice(invoice_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    repo = _InvoiceRepo(db)
    invoice = await repo.get(invoice_id, org_id=ctx.organization_id)
    if invoice is None:
        raise NotFoundError("Invoice not found")
    await repo.soft_delete(invoice)
    await AuditService(db).record(
        action=AuditAction.DELETE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="invoice",
        entity_id=invoice_id,
        summary="Deleted invoice",
    )
    return MessageResponse(message="Invoice deleted")


@router.post(
    "/{invoice_id}/send",
    response_model=InvoiceOut,
    dependencies=[require_permissions("invoices:write")],
)
async def send_invoice(invoice_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> InvoiceOut:
    svc = SalesService(db)
    invoice = await svc.get_invoice(ctx.organization_id, invoice_id)
    invoice = await svc.send_invoice(invoice)
    return InvoiceOut.model_validate(invoice)


@router.post(
    "/{invoice_id}/pay",
    response_model=InvoiceOut,
    dependencies=[require_permissions("invoices:write")],
)
async def pay_invoice(
    invoice_id: uuid.UUID, payload: PayInvoiceRequest, ctx: OrgAuth, db: DbSession
) -> InvoiceOut:
    svc = SalesService(db)
    invoice = await svc.get_invoice(ctx.organization_id, invoice_id)
    invoice = await svc.pay_invoice(invoice, payload.amount)
    await AuditService(db).record(
        action=AuditAction.UPDATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="invoice",
        entity_id=invoice.id,
        summary=f"Recorded payment on invoice {invoice.number}",
    )
    return InvoiceOut.model_validate(invoice)
