"""Analytics dashboard endpoints (all require reports:read within an org)."""

import uuid

from fastapi import APIRouter, Query

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.schemas.analytics import (
    DashboardKPIs,
    FunnelStage,
    HeatmapCell,
    InsightsResponse,
    RevenuePoint,
    SalespersonStat,
    SourceCount,
)
from app.services.analytics import AnalyticsService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "/kpis",
    response_model=DashboardKPIs,
    dependencies=[require_permissions("reports:read")],
)
async def dashboard_kpis(ctx: OrgAuth, db: DbSession) -> DashboardKPIs:
    data = await AnalyticsService(db).dashboard_kpis(ctx.organization_id)
    return DashboardKPIs(**data)


@router.get(
    "/funnel",
    response_model=list[FunnelStage],
    dependencies=[require_permissions("reports:read")],
)
async def pipeline_funnel(
    ctx: OrgAuth, db: DbSession, pipeline_id: uuid.UUID | None = Query(None)
) -> list[FunnelStage]:
    rows = await AnalyticsService(db).pipeline_funnel(ctx.organization_id, pipeline_id)
    return [FunnelStage(**r) for r in rows]


@router.get(
    "/revenue-trend",
    response_model=list[RevenuePoint],
    dependencies=[require_permissions("reports:read")],
)
async def revenue_trend(
    ctx: OrgAuth, db: DbSession, months: int = Query(6, ge=1, le=36)
) -> list[RevenuePoint]:
    rows = await AnalyticsService(db).revenue_trend(ctx.organization_id, months)
    return [RevenuePoint(**r) for r in rows]


@router.get(
    "/leads-by-source",
    response_model=list[SourceCount],
    dependencies=[require_permissions("reports:read")],
)
async def leads_by_source(ctx: OrgAuth, db: DbSession) -> list[SourceCount]:
    rows = await AnalyticsService(db).leads_by_source(ctx.organization_id)
    return [SourceCount(**r) for r in rows]


@router.get(
    "/leads-by-status",
    response_model=list[SourceCount],
    dependencies=[require_permissions("reports:read")],
)
async def leads_by_status(ctx: OrgAuth, db: DbSession) -> list[SourceCount]:
    rows = await AnalyticsService(db).leads_by_status(ctx.organization_id)
    return [SourceCount(**r) for r in rows]


@router.get(
    "/top-salespersons",
    response_model=list[SalespersonStat],
    dependencies=[require_permissions("reports:read")],
)
async def top_salespersons(
    ctx: OrgAuth, db: DbSession, limit: int = Query(5, ge=1, le=50)
) -> list[SalespersonStat]:
    rows = await AnalyticsService(db).top_salespersons(ctx.organization_id, limit)
    return [SalespersonStat(**r) for r in rows]


@router.get(
    "/activity-heatmap",
    response_model=list[HeatmapCell],
    dependencies=[require_permissions("reports:read")],
)
async def activity_heatmap(ctx: OrgAuth, db: DbSession) -> list[HeatmapCell]:
    rows = await AnalyticsService(db).activity_heatmap(ctx.organization_id)
    return [HeatmapCell(**r) for r in rows]


@router.get(
    "/insights",
    response_model=InsightsResponse,
    dependencies=[require_permissions("reports:read")],
)
async def insights(ctx: OrgAuth, db: DbSession) -> InsightsResponse:
    data = await AnalyticsService(db).opportunity_insights(ctx.organization_id)
    return InsightsResponse(**data)
