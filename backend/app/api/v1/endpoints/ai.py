"""AI-assist endpoints (heuristic, no external models). Any org member may use."""

import uuid

from fastapi import APIRouter

from app.api.deps import DbSession, OrgAuth
from app.schemas.analytics import (
    EmailDraft,
    EmailDraftRequest,
    ForecastPrediction,
    NextBestActionRequest,
    NextBestActionResponse,
    ScoreExplanation,
    SummarizeRequest,
    SummaryResponse,
)
from app.services.ai_assist import AIAssistService
from app.services.lead import LeadService

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/draft-email", response_model=EmailDraft)
async def draft_email(payload: EmailDraftRequest, ctx: OrgAuth) -> EmailDraft:
    draft = AIAssistService.draft_email(payload.model_dump())
    return EmailDraft(**draft)


@router.post("/summarize", response_model=SummaryResponse)
async def summarize(payload: SummarizeRequest, ctx: OrgAuth) -> SummaryResponse:
    return SummaryResponse(summary=AIAssistService.summarize_notes(payload.texts))


@router.get("/lead-score/{lead_id}", response_model=ScoreExplanation)
async def lead_score(lead_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> ScoreExplanation:
    lead = await LeadService(db).get(ctx.organization_id, lead_id)
    data = AIAssistService(db).lead_score_explanation(lead)
    return ScoreExplanation(**data)


@router.get("/forecast-prediction", response_model=ForecastPrediction)
async def forecast_prediction(ctx: OrgAuth, db: DbSession) -> ForecastPrediction:
    data = await AIAssistService(db).forecast_prediction(ctx.organization_id)
    return ForecastPrediction(**data)


@router.post("/next-best-action", response_model=NextBestActionResponse)
async def next_best_action(payload: NextBestActionRequest, ctx: OrgAuth) -> NextBestActionResponse:
    action = AIAssistService.next_best_action(payload.model_dump())
    return NextBestActionResponse(action=action)
