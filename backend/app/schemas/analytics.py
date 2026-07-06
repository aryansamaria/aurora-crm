"""Analytics, reporting, and AI-assist response/request schemas."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field


# --- Dashboard KPIs ------------------------------------------------------
class DashboardKPIs(BaseModel):
    total_open_pipeline: float
    weighted_pipeline: float
    won_value_this_month: float
    new_leads_this_month: int
    open_opportunities: int
    activities_due_today: int
    win_rate: float
    avg_deal_size: float


# --- Funnel --------------------------------------------------------------
class FunnelStage(BaseModel):
    stage_id: uuid.UUID
    name: str
    position: int
    count: int
    total_amount: float


# --- Revenue trend -------------------------------------------------------
class RevenuePoint(BaseModel):
    month: str  # YYYY-MM
    value: float


# --- Grouped counts ------------------------------------------------------
class SourceCount(BaseModel):
    label: str
    count: int


# --- Salespersons --------------------------------------------------------
class SalespersonStat(BaseModel):
    owner_id: uuid.UUID | None = None
    name: str
    won_value: float
    deal_count: int


# --- Heatmap -------------------------------------------------------------
class HeatmapCell(BaseModel):
    dow: int  # 0=Sunday .. 6=Saturday (Postgres extract('dow'))
    hour: int
    count: int


# --- Insights ------------------------------------------------------------
class InsightItem(BaseModel):
    id: uuid.UUID
    name: str
    amount: float


class InsightsResponse(BaseModel):
    stalled: list[InsightItem]
    closing_this_month: list[InsightItem]
    at_risk: list[InsightItem]


# --- Reports (generic runner) --------------------------------------------
class ReportRunRequest(BaseModel):
    entity: str = Field(description="Whitelisted entity, e.g. opportunity, lead, activity, invoice")
    group_by: str = Field(description="Whitelisted column to group by")
    metric: Literal["count", "sum"] = "count"
    field: str | None = Field(default=None, description="Numeric column to sum (for metric=sum)")
    filters: dict[str, str] = Field(default_factory=dict)


class ReportRow(BaseModel):
    group: str | None = None
    value: float


class ReportResult(BaseModel):
    entity: str
    group_by: str
    metric: str
    field: str | None = None
    rows: list[ReportRow]


# --- AI assist -----------------------------------------------------------
class EmailDraftRequest(BaseModel):
    contact_name: str | None = None
    company: str | None = None
    opportunity: str | None = None
    purpose: Literal["outreach", "follow_up", "proposal", "check_in"] = "follow_up"
    sender_name: str | None = None


class EmailDraft(BaseModel):
    subject: str
    body: str
    note: str = "Heuristic, template-based draft — review before sending."


class SummarizeRequest(BaseModel):
    texts: list[str] = Field(default_factory=list)


class SummaryResponse(BaseModel):
    summary: str
    note: str = "Extractive heuristic summary (no external model)."


class ScoreFactor(BaseModel):
    label: str
    points: int


class ScoreExplanation(BaseModel):
    score: int
    factors: list[ScoreFactor]
    note: str = "Deterministic rule-based score from LeadService.score_lead."


class ForecastPrediction(BaseModel):
    projected: float
    weighted_open: float
    trend_monthly_avg: float
    confidence_note: str


class NextBestActionRequest(BaseModel):
    entity_type: Literal["lead", "opportunity", "contact", "activity"] = "opportunity"
    status: str | None = None
    days_since_touch: int | None = None
    has_open_activity: bool | None = None
    amount: float | None = None


class NextBestActionResponse(BaseModel):
    action: str
    note: str = "Rule-based recommendation."
