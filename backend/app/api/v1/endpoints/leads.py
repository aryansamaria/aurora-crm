"""Lead endpoints: CRUD plus conversion and scoring."""

from __future__ import annotations

import uuid

from app.api.crud_factory import build_crud_router
from app.api.deps import DbSession, OrgAuth, require_permissions
from app.models.crm import Lead
from app.models.enums import AuditAction
from app.schemas.crm import (
    LeadConvertRequest,
    LeadConvertResult,
    LeadCreate,
    LeadOut,
    LeadUpdate,
)
from app.services.audit import AuditService
from app.services.lead import LeadService

router = build_crud_router(
    prefix="/leads",
    tags=["leads"],
    model=Lead,
    out_schema=LeadOut,
    create_schema=LeadCreate,
    update_schema=LeadUpdate,
    read_perm="leads:read",
    write_perm="leads:write",
    delete_perm="leads:delete",
    searchable_fields=("title", "first_name", "last_name", "email", "company_name"),
    sortable_fields=("title", "created_at", "updated_at", "score", "estimated_value"),
    filter_fields=("status", "source", "priority", "owner_id"),
)


@router.post(
    "/{lead_id}/score",
    response_model=LeadOut,
    dependencies=[require_permissions("leads:write")],
)
async def rescore_lead(lead_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> LeadOut:
    svc = LeadService(db)
    lead = await svc.get(ctx.organization_id, lead_id)
    lead = await svc.rescore(lead)
    return LeadOut.model_validate(lead)


@router.post(
    "/{lead_id}/convert",
    response_model=LeadConvertResult,
    dependencies=[require_permissions("leads:write", "contacts:write", "opportunities:write")],
)
async def convert_lead(
    lead_id: uuid.UUID, payload: LeadConvertRequest, ctx: OrgAuth, db: DbSession
) -> LeadConvertResult:
    svc = LeadService(db)
    lead = await svc.get(ctx.organization_id, lead_id)
    contact, company, opportunity = await svc.convert(
        lead,
        create_opportunity=payload.create_opportunity,
        opportunity_name=payload.opportunity_name,
        pipeline_id=payload.pipeline_id,
        amount=payload.amount,
        create_company=payload.create_company,
        actor_id=ctx.user.id,
    )
    await AuditService(db).record(
        action=AuditAction.UPDATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="lead",
        entity_id=lead.id,
        summary="Converted lead to contact/opportunity",
    )
    return LeadConvertResult(
        contact_id=contact.id,
        company_id=company.id if company else None,
        opportunity_id=opportunity.id if opportunity else None,
    )
