"""Reporting endpoints: forecast plus a safe, whitelisted generic aggregator."""

import uuid
from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import ValidationError
from app.models.crm import Activity, Lead, Opportunity
from app.models.sales import Invoice
from app.schemas.analytics import ReportResult, ReportRow, ReportRunRequest
from app.services.opportunity import OpportunityService

router = APIRouter(prefix="/reports", tags=["reports"])


# Whitelist: entity -> allowed model, group_by columns, summable columns, filters.
# Nothing outside these sets is ever passed to getattr / the query builder.
_REPORT_CONFIG: dict[str, dict[str, Any]] = {
    "lead": {
        "model": Lead,
        "group_by": {"status", "source", "priority", "owner_id"},
        "sum": {"estimated_value", "score"},
        "filters": {"status", "source", "priority", "owner_id"},
    },
    "opportunity": {
        "model": Opportunity,
        "group_by": {"status", "stage_id", "pipeline_id", "priority", "owner_id", "source"},
        "sum": {"amount", "probability"},
        "filters": {"status", "stage_id", "pipeline_id", "priority", "owner_id", "source"},
    },
    "activity": {
        "model": Activity,
        "group_by": {"type", "status", "priority", "owner_id"},
        "sum": {"duration_minutes"},
        "filters": {"type", "status", "priority", "owner_id"},
    },
    "invoice": {
        "model": Invoice,
        "group_by": {"status", "currency", "owner_id"},
        "sum": {"grand_total", "amount_paid", "subtotal", "tax_total"},
        "filters": {"status", "currency", "owner_id"},
    },
}


def _coerce(value: str) -> Any:
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError):
        return value


@router.get("/forecast", dependencies=[require_permissions("reports:read")])
async def forecast(
    ctx: OrgAuth, db: DbSession, pipeline_id: uuid.UUID | None = Query(None)
) -> dict:
    return await OpportunityService(db).forecast(ctx.organization_id, pipeline_id)


@router.post(
    "/run",
    response_model=ReportResult,
    dependencies=[require_permissions("reports:read")],
)
async def run_report(payload: ReportRunRequest, ctx: OrgAuth, db: DbSession) -> ReportResult:
    config = _REPORT_CONFIG.get(payload.entity)
    if config is None:
        raise ValidationError(
            f"Unknown entity '{payload.entity}'",
            details={"allowed": sorted(_REPORT_CONFIG)},
        )
    model = config["model"]

    if payload.group_by not in config["group_by"]:
        raise ValidationError(
            f"Cannot group '{payload.entity}' by '{payload.group_by}'",
            details={"allowed": sorted(config["group_by"])},
        )
    group_col = getattr(model, payload.group_by)

    if payload.metric == "sum":
        if not payload.field or payload.field not in config["sum"]:
            raise ValidationError(
                f"metric=sum requires a numeric 'field' in {sorted(config['sum'])}",
                details={"allowed": sorted(config["sum"])},
            )
        agg = func.coalesce(func.sum(getattr(model, payload.field)), 0)
    else:
        agg = func.count()

    conditions = [model.organization_id == ctx.organization_id, model.deleted_at.is_(None)]
    for key, raw in payload.filters.items():
        if key not in config["filters"]:
            raise ValidationError(
                f"Cannot filter '{payload.entity}' by '{key}'",
                details={"allowed": sorted(config["filters"])},
            )
        conditions.append(getattr(model, key) == _coerce(raw))

    stmt = select(group_col, agg).where(*conditions).group_by(group_col).order_by(agg.desc())
    rows = (await db.execute(stmt)).all()
    return ReportResult(
        entity=payload.entity,
        group_by=payload.group_by,
        metric=payload.metric,
        field=payload.field if payload.metric == "sum" else None,
        rows=[
            ReportRow(group=str(g) if g is not None else None, value=float(v or 0)) for g, v in rows
        ],
    )
