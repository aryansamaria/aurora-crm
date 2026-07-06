"""Opportunity endpoints: CRUD plus move, win, lose, reopen, duplicate, forecast."""

from __future__ import annotations

import uuid

from fastapi import Query

from app.api.crud_factory import build_crud_router
from app.api.deps import DbSession, OrgAuth, require_permissions
from app.models.crm import Opportunity
from app.models.enums import AuditAction, WebhookEvent
from app.schemas.crm import (
    LoseOpportunityRequest,
    MoveOpportunityRequest,
    OpportunityCreate,
    OpportunityOut,
    OpportunityUpdate,
    WinOpportunityRequest,
)
from app.services.audit import AuditService
from app.services.opportunity import OpportunityService

router = build_crud_router(
    prefix="/opportunities",
    tags=["opportunities"],
    model=Opportunity,
    out_schema=OpportunityOut,
    create_schema=OpportunityCreate,
    update_schema=OpportunityUpdate,
    read_perm="opportunities:read",
    write_perm="opportunities:write",
    delete_perm="opportunities:delete",
    searchable_fields=("name", "description"),
    sortable_fields=(
        "name",
        "created_at",
        "updated_at",
        "amount",
        "expected_close_date",
        "board_position",
    ),
    filter_fields=(
        "pipeline_id",
        "stage_id",
        "status",
        "priority",
        "owner_id",
        "company_id",
        "contact_id",
    ),
)


@router.post(
    "/{opp_id}/move",
    response_model=OpportunityOut,
    dependencies=[require_permissions("opportunities:write")],
)
async def move_opportunity(
    opp_id: uuid.UUID, payload: MoveOpportunityRequest, ctx: OrgAuth, db: DbSession
) -> OpportunityOut:
    svc = OpportunityService(db)
    opp = await svc.get(ctx.organization_id, opp_id)
    opp = await svc.move(opp, stage_id=payload.stage_id, board_position=payload.board_position)
    await AuditService(db).record(
        action=AuditAction.UPDATE,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type="opportunity",
        entity_id=opp.id,
        summary=f"Moved opportunity to stage {payload.stage_id}",
    )
    from app.services.events import emit_event

    await emit_event(
        db, ctx.organization_id, WebhookEvent.OPPORTUNITY_STAGE_CHANGED, "opportunity", opp.id
    )
    return OpportunityOut.model_validate(opp)


@router.post(
    "/{opp_id}/win",
    response_model=OpportunityOut,
    dependencies=[require_permissions("opportunities:write")],
)
async def win_opportunity(
    opp_id: uuid.UUID, payload: WinOpportunityRequest, ctx: OrgAuth, db: DbSession
) -> OpportunityOut:
    svc = OpportunityService(db)
    opp = await svc.get(ctx.organization_id, opp_id)
    opp = await svc.win(opp, payload.win_reason)
    from app.services.events import emit_event

    await emit_event(db, ctx.organization_id, WebhookEvent.OPPORTUNITY_WON, "opportunity", opp.id)
    return OpportunityOut.model_validate(opp)


@router.post(
    "/{opp_id}/lose",
    response_model=OpportunityOut,
    dependencies=[require_permissions("opportunities:write")],
)
async def lose_opportunity(
    opp_id: uuid.UUID, payload: LoseOpportunityRequest, ctx: OrgAuth, db: DbSession
) -> OpportunityOut:
    svc = OpportunityService(db)
    opp = await svc.get(ctx.organization_id, opp_id)
    opp = await svc.lose(opp, payload.lost_reason_id)
    from app.services.events import emit_event

    await emit_event(db, ctx.organization_id, WebhookEvent.OPPORTUNITY_LOST, "opportunity", opp.id)
    return OpportunityOut.model_validate(opp)


@router.post(
    "/{opp_id}/reopen",
    response_model=OpportunityOut,
    dependencies=[require_permissions("opportunities:write")],
)
async def reopen_opportunity(opp_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> OpportunityOut:
    svc = OpportunityService(db)
    opp = await svc.get(ctx.organization_id, opp_id)
    opp = await svc.reopen(opp)
    return OpportunityOut.model_validate(opp)


@router.post(
    "/{opp_id}/duplicate",
    response_model=OpportunityOut,
    status_code=201,
    dependencies=[require_permissions("opportunities:write")],
)
async def duplicate_opportunity(opp_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> OpportunityOut:
    svc = OpportunityService(db)
    opp = await svc.get(ctx.organization_id, opp_id)
    clone = await svc.duplicate(opp, ctx.user.id)
    return OpportunityOut.model_validate(clone)


@router.get(
    "/reports/forecast",
    dependencies=[require_permissions("opportunities:read")],
)
async def forecast(
    ctx: OrgAuth, db: DbSession, pipeline_id: uuid.UUID | None = Query(None)
) -> dict:
    return await OpportunityService(db).forecast(ctx.organization_id, pipeline_id)
