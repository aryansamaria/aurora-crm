"""Audit log query endpoint."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.models.audit import AuditLog
from app.schemas.common import ORMModel, Page, PaginationParams

router = APIRouter(prefix="/audit-logs", tags=["audit"])


class AuditLogOut(ORMModel):
    id: uuid.UUID
    created_at: datetime
    action: str
    actor_id: uuid.UUID | None = None
    actor_email: str | None = None
    entity_type: str | None = None
    entity_id: uuid.UUID | None = None
    summary: str | None = None
    changes: dict | None = None
    ip_address: str | None = None


@router.get(
    "",
    response_model=Page[AuditLogOut],
    dependencies=[require_permissions("audit:read")],
)
async def list_audit_logs(
    ctx: OrgAuth,
    db: DbSession,
    params: PaginationParams = Depends(),
    action: str | None = None,
    entity_type: str | None = None,
) -> Page[AuditLogOut]:
    conditions = [AuditLog.organization_id == ctx.organization_id]
    if action:
        conditions.append(AuditLog.action == action)
    if entity_type:
        conditions.append(AuditLog.entity_type == entity_type)

    from sqlalchemy import func

    total = await db.scalar(select(func.count()).select_from(AuditLog).where(*conditions))
    stmt = (
        select(AuditLog)
        .where(*conditions)
        .order_by(AuditLog.created_at.desc())
        .offset((params.page - 1) * params.page_size)
        .limit(params.page_size)
    )
    rows = (await db.execute(stmt)).scalars().all()
    items = [AuditLogOut.model_validate(r) for r in rows]
    return Page.build(items, int(total or 0), params.page, params.page_size)
