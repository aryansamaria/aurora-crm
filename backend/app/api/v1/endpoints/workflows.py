"""Automation workflow endpoints: CRUD plus run history and dry-run testing."""

import uuid

from fastapi import Query
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.api.crud_factory import build_crud_router
from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.automation import Workflow, WorkflowRun
from app.schemas.automation import (
    WorkflowCreate,
    WorkflowOut,
    WorkflowRunOut,
    WorkflowTestRequest,
    WorkflowTestResult,
    WorkflowUpdate,
)

router = build_crud_router(
    prefix="/workflows",
    tags=["workflows"],
    model=Workflow,
    out_schema=WorkflowOut,
    create_schema=WorkflowCreate,
    update_schema=WorkflowUpdate,
    read_perm="workflows:manage",
    write_perm="workflows:manage",
    delete_perm="workflows:manage",
    searchable_fields=("name", "description"),
    sortable_fields=("name", "created_at", "updated_at", "run_count", "last_run_at"),
    filter_fields=("entity_type", "trigger", "is_active"),
    entity_type="workflow",
)


async def _get_workflow(db: DbSession, org_id: uuid.UUID, workflow_id: uuid.UUID) -> Workflow:
    stmt = select(Workflow).where(
        Workflow.id == workflow_id,
        Workflow.organization_id == org_id,
        Workflow.deleted_at.is_(None),
    )
    wf = (await db.execute(stmt)).scalar_one_or_none()
    if wf is None:
        raise NotFoundError("Workflow not found")
    return wf


@router.get(
    "/{workflow_id}/runs",
    response_model=list[WorkflowRunOut],
    dependencies=[require_permissions("workflows:manage")],
)
async def list_workflow_runs(
    workflow_id: uuid.UUID,
    ctx: OrgAuth,
    db: DbSession,
    limit: int = Query(25, ge=1, le=100),
) -> list[WorkflowRunOut]:
    await _get_workflow(db, ctx.organization_id, workflow_id)
    stmt = (
        select(WorkflowRun)
        .where(
            WorkflowRun.workflow_id == workflow_id,
            WorkflowRun.organization_id == ctx.organization_id,
        )
        .order_by(WorkflowRun.created_at.desc())
        .limit(limit)
    )
    return [WorkflowRunOut.model_validate(r) for r in (await db.execute(stmt)).scalars()]


@router.post(
    "/{workflow_id}/test",
    response_model=WorkflowTestResult,
    dependencies=[require_permissions("workflows:manage")],
)
async def test_workflow(
    workflow_id: uuid.UUID, payload: WorkflowTestRequest, ctx: OrgAuth, db: DbSession
) -> WorkflowTestResult:
    # Validate ownership on the async session before running the sync engine.
    await _get_workflow(db, ctx.organization_id, workflow_id)
    entity_id = payload.entity_id

    def _run() -> dict:
        from app.services.automation_runner import execute_workflow
        from app.workers.db import worker_session

        with worker_session() as sync_db:
            wf = sync_db.get(Workflow, workflow_id)
            run = execute_workflow(sync_db, wf, entity_id)
            return {"run_id": run.id, "status": run.status, "log": list(run.log or [])}

    result = await run_in_threadpool(_run)
    return WorkflowTestResult(**result)
