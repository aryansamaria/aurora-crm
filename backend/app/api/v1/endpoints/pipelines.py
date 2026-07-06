"""Pipeline, stage, and kanban board endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC

from fastapi import APIRouter, status

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.schemas.common import MessageResponse
from app.schemas.crm import (
    KanbanBoard,
    KanbanCard,
    KanbanColumn,
    PipelineCreate,
    PipelineOut,
    PipelineUpdate,
    StageCreate,
    StageOut,
    StageUpdate,
)
from app.services.opportunity import OpportunityService, PipelineService

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


@router.get(
    "", response_model=list[PipelineOut], dependencies=[require_permissions("opportunities:read")]
)
async def list_pipelines(ctx: OrgAuth, db: DbSession) -> list[PipelineOut]:
    pipelines = await PipelineService(db).list_pipelines(ctx.organization_id)
    return [PipelineOut.model_validate(p) for p in pipelines]


@router.post(
    "",
    response_model=PipelineOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("pipelines:manage")],
)
async def create_pipeline(payload: PipelineCreate, ctx: OrgAuth, db: DbSession) -> PipelineOut:
    p = await PipelineService(db).create_pipeline(
        ctx.organization_id,
        name=payload.name,
        description=payload.description,
        is_default=payload.is_default,
    )
    return PipelineOut.model_validate(p)


@router.get(
    "/{pipeline_id}",
    response_model=PipelineOut,
    dependencies=[require_permissions("opportunities:read")],
)
async def get_pipeline(pipeline_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> PipelineOut:
    p = await PipelineService(db).get_pipeline(ctx.organization_id, pipeline_id)
    return PipelineOut.model_validate(p)


@router.patch(
    "/{pipeline_id}",
    response_model=PipelineOut,
    dependencies=[require_permissions("pipelines:manage")],
)
async def update_pipeline(
    pipeline_id: uuid.UUID, payload: PipelineUpdate, ctx: OrgAuth, db: DbSession
) -> PipelineOut:
    svc = PipelineService(db)
    p = await svc.get_pipeline(ctx.organization_id, pipeline_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("is_default"):
        await svc._clear_default(ctx.organization_id)
    for k, v in data.items():
        setattr(p, k, v)
    await db.flush()
    await db.refresh(p)
    await p.awaitable_attrs.stages
    return PipelineOut.model_validate(p)


@router.delete(
    "/{pipeline_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("pipelines:manage")],
)
async def delete_pipeline(pipeline_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    from datetime import datetime

    p = await PipelineService(db).get_pipeline(ctx.organization_id, pipeline_id)
    p.deleted_at = datetime.now(UTC)
    await db.flush()
    return MessageResponse(message="Pipeline archived")


# --- stages --------------------------------------------------------------
@router.post(
    "/{pipeline_id}/stages",
    response_model=StageOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("pipelines:manage")],
)
async def add_stage(
    pipeline_id: uuid.UUID, payload: StageCreate, ctx: OrgAuth, db: DbSession
) -> StageOut:
    svc = PipelineService(db)
    p = await svc.get_pipeline(ctx.organization_id, pipeline_id)
    stage = await svc.add_stage(
        p,
        name=payload.name,
        probability=payload.probability,
        color=payload.color,
        is_won=payload.is_won,
        is_lost=payload.is_lost,
        position=payload.position,
    )
    return StageOut.model_validate(stage)


@router.patch(
    "/{pipeline_id}/stages/{stage_id}",
    response_model=StageOut,
    dependencies=[require_permissions("pipelines:manage")],
)
async def update_stage(
    pipeline_id: uuid.UUID, stage_id: uuid.UUID, payload: StageUpdate, ctx: OrgAuth, db: DbSession
) -> StageOut:
    svc = PipelineService(db)
    stage = await svc.get_stage(ctx.organization_id, stage_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(stage, k, v)
    await db.flush()
    await db.refresh(stage)
    return StageOut.model_validate(stage)


@router.post(
    "/{pipeline_id}/stages/reorder",
    response_model=MessageResponse,
    dependencies=[require_permissions("pipelines:manage")],
)
async def reorder_stages(
    pipeline_id: uuid.UUID, ordered_ids: list[uuid.UUID], ctx: OrgAuth, db: DbSession
) -> MessageResponse:
    svc = PipelineService(db)
    p = await svc.get_pipeline(ctx.organization_id, pipeline_id)
    await svc.reorder_stages(p, ordered_ids)
    return MessageResponse(message="Stages reordered")


@router.delete(
    "/{pipeline_id}/stages/{stage_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("pipelines:manage")],
)
async def delete_stage(
    pipeline_id: uuid.UUID, stage_id: uuid.UUID, ctx: OrgAuth, db: DbSession
) -> MessageResponse:
    svc = PipelineService(db)
    stage = await svc.get_stage(ctx.organization_id, stage_id)
    await svc.delete_stage(stage)
    return MessageResponse(message="Stage deleted")


# --- kanban --------------------------------------------------------------
@router.get(
    "/{pipeline_id}/board",
    response_model=KanbanBoard,
    dependencies=[require_permissions("opportunities:read")],
)
async def kanban_board(pipeline_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> KanbanBoard:
    psvc = PipelineService(db)
    pipeline = await psvc.get_pipeline(ctx.organization_id, pipeline_id)
    columns_raw = await OpportunityService(db).kanban(ctx.organization_id, pipeline)
    columns = [
        KanbanColumn(
            stage=StageOut.model_validate(c["stage"]),
            cards=[KanbanCard.model_validate(card) for card in c["cards"]],
            total_amount=c["total_amount"],
            weighted_amount=c["weighted_amount"],
            count=c["count"],
        )
        for c in columns_raw
    ]
    return KanbanBoard(pipeline=PipelineOut.model_validate(pipeline), columns=columns)
