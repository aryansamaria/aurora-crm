"""Pipeline, stage, and opportunity business logic (kanban, move, win/lose, forecast)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.crm import Opportunity, Pipeline, Stage
from app.models.enums import OpportunityStatus


class PipelineService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_pipelines(self, org_id: uuid.UUID) -> list[Pipeline]:
        stmt = (
            select(Pipeline)
            .where(Pipeline.organization_id == org_id, Pipeline.deleted_at.is_(None))
            .order_by(Pipeline.position, Pipeline.created_at)
        )
        pipelines = list((await self.session.execute(stmt)).scalars().all())
        for p in pipelines:
            await p.awaitable_attrs.stages
        return pipelines

    async def get_pipeline(self, org_id: uuid.UUID, pipeline_id: uuid.UUID) -> Pipeline:
        pipeline = await self.session.get(Pipeline, pipeline_id)
        if (
            pipeline is None
            or pipeline.organization_id != org_id
            or pipeline.deleted_at is not None
        ):
            raise NotFoundError("Pipeline not found")
        await pipeline.awaitable_attrs.stages
        return pipeline

    async def create_pipeline(
        self, org_id: uuid.UUID, *, name: str, description: str | None, is_default: bool
    ) -> Pipeline:
        if is_default:
            await self._clear_default(org_id)
        count = await self.session.scalar(
            select(func.count()).select_from(Pipeline).where(Pipeline.organization_id == org_id)
        )
        pipeline = Pipeline(
            organization_id=org_id,
            name=name,
            description=description,
            is_default=is_default,
            position=int(count or 0),
        )
        self.session.add(pipeline)
        await self.session.flush()
        await pipeline.awaitable_attrs.stages
        return pipeline

    async def _clear_default(self, org_id: uuid.UUID) -> None:
        stmt = select(Pipeline).where(
            Pipeline.organization_id == org_id, Pipeline.is_default.is_(True)
        )
        for p in (await self.session.execute(stmt)).scalars():
            p.is_default = False

    async def add_stage(
        self,
        pipeline: Pipeline,
        *,
        name: str,
        probability: int,
        color: str,
        is_won: bool,
        is_lost: bool,
        position: int | None,
    ) -> Stage:
        if position is None:
            position = len(pipeline.stages)
        stage = Stage(
            organization_id=pipeline.organization_id,
            pipeline_id=pipeline.id,
            name=name,
            probability=probability,
            color=color,
            is_won=is_won,
            is_lost=is_lost,
            position=position,
        )
        self.session.add(stage)
        await self.session.flush()
        return stage

    async def get_stage(self, org_id: uuid.UUID, stage_id: uuid.UUID) -> Stage:
        stage = await self.session.get(Stage, stage_id)
        if stage is None or stage.organization_id != org_id or stage.deleted_at is not None:
            raise NotFoundError("Stage not found")
        return stage

    async def reorder_stages(self, pipeline: Pipeline, ordered_ids: list[uuid.UUID]) -> None:
        by_id = {s.id: s for s in pipeline.stages}
        for pos, sid in enumerate(ordered_ids):
            if sid in by_id:
                by_id[sid].position = pos
        await self.session.flush()

    async def delete_stage(self, stage: Stage) -> None:
        open_count = await self.session.scalar(
            select(func.count())
            .select_from(Opportunity)
            .where(Opportunity.stage_id == stage.id, Opportunity.deleted_at.is_(None))
        )
        if open_count:
            raise ConflictError("Cannot delete a stage that still contains opportunities")
        stage.deleted_at = datetime.now(UTC)
        await self.session.flush()


class OpportunityService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, org_id: uuid.UUID, opp_id: uuid.UUID) -> Opportunity:
        opp = await self.session.get(Opportunity, opp_id)
        if opp is None or opp.organization_id != org_id or opp.deleted_at is not None:
            raise NotFoundError("Opportunity not found")
        return opp

    async def kanban(self, org_id: uuid.UUID, pipeline: Pipeline) -> list[dict]:
        stmt = (
            select(Opportunity)
            .where(
                Opportunity.organization_id == org_id,
                Opportunity.pipeline_id == pipeline.id,
                Opportunity.status == OpportunityStatus.OPEN,
                Opportunity.deleted_at.is_(None),
            )
            .order_by(Opportunity.board_position, Opportunity.created_at)
        )
        opps = list((await self.session.execute(stmt)).scalars().all())
        by_stage: dict[uuid.UUID, list[Opportunity]] = {}
        for o in opps:
            by_stage.setdefault(o.stage_id, []).append(o)

        columns = []
        for stage in pipeline.stages:
            cards = by_stage.get(stage.id, [])
            total = sum((c.amount or Decimal(0)) for c in cards)
            weighted = sum((c.expected_revenue for c in cards), Decimal(0))
            columns.append(
                {
                    "stage": stage,
                    "cards": cards,
                    "total_amount": total,
                    "weighted_amount": weighted,
                    "count": len(cards),
                }
            )
        return columns

    async def move(
        self, opp: Opportunity, *, stage_id: uuid.UUID, board_position: int
    ) -> Opportunity:
        stage = await self.session.get(Stage, stage_id)
        if stage is None or stage.pipeline_id != opp.pipeline_id:
            raise ValidationError("Target stage does not belong to this pipeline")
        opp.stage_id = stage_id
        opp.board_position = board_position
        opp.probability = stage.probability
        if stage.is_won:
            opp.status = OpportunityStatus.WON
            opp.closed_at = datetime.now(UTC)
        elif stage.is_lost:
            opp.status = OpportunityStatus.LOST
            opp.closed_at = datetime.now(UTC)
        else:
            opp.status = OpportunityStatus.OPEN
            opp.closed_at = None
        await self.session.flush()
        return opp

    async def win(self, opp: Opportunity, win_reason: str | None) -> Opportunity:
        won_stage = await self._terminal_stage(opp.pipeline_id, won=True)
        if won_stage:
            opp.stage_id = won_stage.id
        opp.status = OpportunityStatus.WON
        opp.probability = 100
        opp.win_reason = win_reason
        opp.closed_at = datetime.now(UTC)
        await self.session.flush()
        return opp

    async def lose(self, opp: Opportunity, lost_reason_id: uuid.UUID | None) -> Opportunity:
        lost_stage = await self._terminal_stage(opp.pipeline_id, won=False)
        if lost_stage:
            opp.stage_id = lost_stage.id
        opp.status = OpportunityStatus.LOST
        opp.probability = 0
        opp.lost_reason_id = lost_reason_id
        opp.closed_at = datetime.now(UTC)
        await self.session.flush()
        return opp

    async def reopen(self, opp: Opportunity) -> Opportunity:
        first = await self.session.scalar(
            select(Stage)
            .where(Stage.pipeline_id == opp.pipeline_id, Stage.deleted_at.is_(None))
            .order_by(Stage.position)
        )
        opp.status = OpportunityStatus.OPEN
        opp.closed_at = None
        if first:
            opp.stage_id = first.id
            opp.probability = first.probability
        await self.session.flush()
        return opp

    async def _terminal_stage(self, pipeline_id: uuid.UUID, *, won: bool) -> Stage | None:
        col = Stage.is_won if won else Stage.is_lost
        return await self.session.scalar(
            select(Stage).where(
                Stage.pipeline_id == pipeline_id, col.is_(True), Stage.deleted_at.is_(None)
            )
        )

    async def duplicate(self, opp: Opportunity, actor_id: uuid.UUID) -> Opportunity:
        clone = Opportunity(
            organization_id=opp.organization_id,
            name=f"{opp.name} (copy)",
            pipeline_id=opp.pipeline_id,
            stage_id=opp.stage_id,
            contact_id=opp.contact_id,
            company_id=opp.company_id,
            amount=opp.amount,
            currency=opp.currency,
            probability=opp.probability,
            priority=opp.priority,
            expected_close_date=opp.expected_close_date,
            source=opp.source,
            description=opp.description,
            owner_id=opp.owner_id,
            created_by_id=actor_id,
            custom_fields=dict(opp.custom_fields or {}),
        )
        self.session.add(clone)
        await self.session.flush()
        return clone

    async def forecast(self, org_id: uuid.UUID, pipeline_id: uuid.UUID | None = None) -> dict:
        conditions = [
            Opportunity.organization_id == org_id,
            Opportunity.deleted_at.is_(None),
        ]
        if pipeline_id:
            conditions.append(Opportunity.pipeline_id == pipeline_id)

        open_stmt = select(
            func.count(),
            func.coalesce(func.sum(Opportunity.amount), 0),
            func.coalesce(func.sum(Opportunity.amount * Opportunity.probability / 100), 0),
        ).where(*conditions, Opportunity.status == OpportunityStatus.OPEN)
        open_count, open_total, weighted = (await self.session.execute(open_stmt)).one()

        won_stmt = select(func.count(), func.coalesce(func.sum(Opportunity.amount), 0)).where(
            *conditions, Opportunity.status == OpportunityStatus.WON
        )
        won_count, won_total = (await self.session.execute(won_stmt)).one()

        lost_stmt = select(func.count()).where(
            *conditions, Opportunity.status == OpportunityStatus.LOST
        )
        lost_count = (await self.session.execute(lost_stmt)).scalar_one()

        closed = won_count + lost_count
        win_rate = (won_count / closed * 100) if closed else 0
        return {
            "open_count": int(open_count),
            "open_value": float(open_total),
            "weighted_value": float(weighted),
            "won_count": int(won_count),
            "won_value": float(won_total),
            "lost_count": int(lost_count),
            "win_rate": round(win_rate, 1),
        }
