"""Analytics service: efficient SQL aggregates for dashboards and reports.

All figures are produced with server-side SQL aggregation (``func.count``/``sum``/
``coalesce`` + ``group_by``) — never by materializing full tables into Python.
The heavier aggregates are cached in Redis for 60 seconds, keyed by organization.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import Numeric, and_, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import cache_get_json, cache_set_json
from app.models.crm import Activity, Lead, Opportunity, Pipeline, Stage
from app.models.enums import ActivityStatus, OpportunityStatus
from app.models.identity import User

_CACHE_TTL = 60


def _f(value: Any) -> float:
    return float(value) if value is not None else 0.0


def _month_start(dt: datetime) -> datetime:
    return dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _cached(self, key: str, producer: Callable[[], Awaitable[Any]]) -> Any:
        cached = await cache_get_json(key)
        if cached is not None:
            return cached
        value = await producer()
        await cache_set_json(key, value, ttl_seconds=_CACHE_TTL)
        return value

    # -- KPIs -------------------------------------------------------------
    async def dashboard_kpis(self, org_id: uuid.UUID) -> dict:
        return await self._cached(f"analytics:{org_id}:kpis", lambda: self._dashboard_kpis(org_id))

    async def _dashboard_kpis(self, org_id: uuid.UUID) -> dict:
        now = datetime.now(UTC)
        month_start = _month_start(now)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow_start = today_start + timedelta(days=1)

        base = [Opportunity.organization_id == org_id, Opportunity.deleted_at.is_(None)]

        open_stmt = select(
            func.count(),
            func.coalesce(func.sum(Opportunity.amount), 0),
            func.coalesce(func.sum(Opportunity.amount * Opportunity.probability / 100), 0),
        ).where(*base, Opportunity.status == OpportunityStatus.OPEN)
        open_count, open_total, weighted = (await self.session.execute(open_stmt)).one()

        won_month_stmt = select(func.coalesce(func.sum(Opportunity.amount), 0)).where(
            *base,
            Opportunity.status == OpportunityStatus.WON,
            Opportunity.closed_at >= month_start,
        )
        won_month = (await self.session.execute(won_month_stmt)).scalar_one()

        # win rate + avg won deal size across all-time closed deals
        won_agg = select(func.count(), func.coalesce(func.avg(Opportunity.amount), 0)).where(
            *base, Opportunity.status == OpportunityStatus.WON
        )
        won_count, avg_deal = (await self.session.execute(won_agg)).one()
        lost_count = (
            await self.session.execute(
                select(func.count()).where(*base, Opportunity.status == OpportunityStatus.LOST)
            )
        ).scalar_one()

        new_leads = (
            await self.session.execute(
                select(func.count()).where(
                    Lead.organization_id == org_id,
                    Lead.deleted_at.is_(None),
                    Lead.created_at >= month_start,
                )
            )
        ).scalar_one()

        due_today = (
            await self.session.execute(
                select(func.count()).where(
                    Activity.organization_id == org_id,
                    Activity.deleted_at.is_(None),
                    Activity.due_at >= today_start,
                    Activity.due_at < tomorrow_start,
                    Activity.status.notin_([ActivityStatus.DONE, ActivityStatus.CANCELLED]),
                )
            )
        ).scalar_one()

        closed = int(won_count) + int(lost_count)
        win_rate = round(int(won_count) / closed * 100, 1) if closed else 0.0

        return {
            "total_open_pipeline": _f(open_total),
            "weighted_pipeline": round(_f(weighted), 2),
            "won_value_this_month": _f(won_month),
            "new_leads_this_month": int(new_leads),
            "open_opportunities": int(open_count),
            "activities_due_today": int(due_today),
            "win_rate": win_rate,
            "avg_deal_size": round(_f(avg_deal), 2),
        }

    # -- Funnel -----------------------------------------------------------
    async def pipeline_funnel(
        self, org_id: uuid.UUID, pipeline_id: uuid.UUID | None = None
    ) -> list[dict]:
        key = f"analytics:{org_id}:funnel:{pipeline_id or 'default'}"
        return await self._cached(key, lambda: self._pipeline_funnel(org_id, pipeline_id))

    async def _resolve_pipeline_id(
        self, org_id: uuid.UUID, pipeline_id: uuid.UUID | None
    ) -> uuid.UUID | None:
        if pipeline_id is not None:
            return pipeline_id
        return await self.session.scalar(
            select(Pipeline.id)
            .where(Pipeline.organization_id == org_id, Pipeline.deleted_at.is_(None))
            .order_by(Pipeline.is_default.desc(), Pipeline.position)
        )

    async def _pipeline_funnel(
        self, org_id: uuid.UUID, pipeline_id: uuid.UUID | None
    ) -> list[dict]:
        pid = await self._resolve_pipeline_id(org_id, pipeline_id)
        if pid is None:
            return []
        stmt = (
            select(
                Stage.id,
                Stage.name,
                Stage.position,
                func.count(Opportunity.id),
                func.coalesce(func.sum(Opportunity.amount), 0),
            )
            .select_from(Stage)
            .outerjoin(
                Opportunity,
                and_(
                    Opportunity.stage_id == Stage.id,
                    Opportunity.organization_id == org_id,
                    Opportunity.deleted_at.is_(None),
                ),
            )
            .where(
                Stage.organization_id == org_id,
                Stage.pipeline_id == pid,
                Stage.deleted_at.is_(None),
            )
            .group_by(Stage.id, Stage.name, Stage.position)
            .order_by(Stage.position)
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "stage_id": str(sid),
                "name": name,
                "position": int(pos),
                "count": int(count),
                "total_amount": _f(total),
            }
            for sid, name, pos, count, total in rows
        ]

    # -- Revenue trend ----------------------------------------------------
    async def revenue_trend(self, org_id: uuid.UUID, months: int = 6) -> list[dict]:
        key = f"analytics:{org_id}:revenue_trend:{months}"
        return await self._cached(key, lambda: self._revenue_trend(org_id, months))

    async def _revenue_trend(self, org_id: uuid.UUID, months: int) -> list[dict]:
        now = datetime.now(UTC)
        start = _month_start(now)
        for _ in range(months - 1):
            start = _month_start(start - timedelta(days=1))

        month_col = func.date_trunc("month", Opportunity.closed_at)
        stmt = (
            select(month_col.label("m"), func.coalesce(func.sum(Opportunity.amount), 0))
            .where(
                Opportunity.organization_id == org_id,
                Opportunity.deleted_at.is_(None),
                Opportunity.status == OpportunityStatus.WON,
                Opportunity.closed_at >= start,
            )
            .group_by("m")
            .order_by("m")
        )
        rows = (await self.session.execute(stmt)).all()
        by_month = {m.strftime("%Y-%m"): _f(v) for m, v in rows if m is not None}

        # Fill every month in the window so the series is continuous.
        result: list[dict] = []
        cursor = start
        for _ in range(months):
            label = cursor.strftime("%Y-%m")
            result.append({"month": label, "value": by_month.get(label, 0.0)})
            # advance one month
            cursor = _month_start(cursor + timedelta(days=32))
        return result

    # -- Grouped lead counts ---------------------------------------------
    async def leads_by_source(self, org_id: uuid.UUID) -> list[dict]:
        return await self._grouped_count(org_id, Lead, Lead.source)

    async def leads_by_status(self, org_id: uuid.UUID) -> list[dict]:
        return await self._grouped_count(org_id, Lead, Lead.status)

    async def _grouped_count(self, org_id: uuid.UUID, model: Any, column: Any) -> list[dict]:
        stmt = (
            select(column, func.count())
            .where(model.organization_id == org_id, model.deleted_at.is_(None))
            .group_by(column)
            .order_by(func.count().desc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [{"label": str(label), "count": int(count)} for label, count in rows]

    # -- Top salespersons -------------------------------------------------
    async def top_salespersons(self, org_id: uuid.UUID, limit: int = 5) -> list[dict]:
        key = f"analytics:{org_id}:top_sales:{limit}"
        return await self._cached(key, lambda: self._top_salespersons(org_id, limit))

    async def _top_salespersons(self, org_id: uuid.UUID, limit: int) -> list[dict]:
        stmt = (
            select(
                Opportunity.owner_id,
                User.full_name,
                func.coalesce(func.sum(Opportunity.amount), 0),
                func.count(Opportunity.id),
            )
            .select_from(Opportunity)
            .outerjoin(User, User.id == Opportunity.owner_id)
            .where(
                Opportunity.organization_id == org_id,
                Opportunity.deleted_at.is_(None),
                Opportunity.status == OpportunityStatus.WON,
            )
            .group_by(Opportunity.owner_id, User.full_name)
            .order_by(func.coalesce(func.sum(Opportunity.amount), 0).desc())
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "owner_id": str(owner_id) if owner_id else None,
                "name": name or "Unassigned",
                "won_value": _f(total),
                "deal_count": int(count),
            }
            for owner_id, name, total, count in rows
        ]

    # -- Activity heatmap -------------------------------------------------
    async def activity_heatmap(self, org_id: uuid.UUID) -> list[dict]:
        key = f"analytics:{org_id}:heatmap"
        return await self._cached(key, lambda: self._activity_heatmap(org_id))

    async def _activity_heatmap(self, org_id: uuid.UUID) -> list[dict]:
        dow = cast(func.extract("dow", Activity.due_at), Numeric)
        hour = cast(func.extract("hour", Activity.due_at), Numeric)
        stmt = (
            select(dow.label("dow"), hour.label("hour"), func.count())
            .where(
                Activity.organization_id == org_id,
                Activity.deleted_at.is_(None),
                Activity.due_at.is_not(None),
            )
            .group_by("dow", "hour")
            .order_by("dow", "hour")
        )
        rows = (await self.session.execute(stmt)).all()
        return [{"dow": int(d), "hour": int(h), "count": int(count)} for d, h, count in rows]

    # -- Insights ---------------------------------------------------------
    async def opportunity_insights(self, org_id: uuid.UUID) -> dict:
        key = f"analytics:{org_id}:insights"
        return await self._cached(key, lambda: self._opportunity_insights(org_id))

    async def _opportunity_insights(self, org_id: uuid.UUID) -> dict:
        now = datetime.now(UTC)
        today = date.today()
        stale_before = now - timedelta(days=14)
        month_end = _month_start(_month_start(now) + timedelta(days=32)) - timedelta(days=1)
        month_end = month_end.date()

        base = [
            Opportunity.organization_id == org_id,
            Opportunity.deleted_at.is_(None),
            Opportunity.status == OpportunityStatus.OPEN,
        ]

        async def _rows(*extra) -> list[dict]:
            stmt = (
                select(Opportunity.id, Opportunity.name, Opportunity.amount)
                .where(*base, *extra)
                .order_by(Opportunity.amount.desc())
                .limit(25)
            )
            return [
                {"id": str(i), "name": n, "amount": _f(a)}
                for i, n, a in (await self.session.execute(stmt)).all()
            ]

        stalled = await _rows(Opportunity.updated_at < stale_before)
        closing = await _rows(
            Opportunity.expected_close_date >= today,
            Opportunity.expected_close_date <= month_end,
        )
        at_risk = await _rows(Opportunity.expected_close_date < today)
        return {"stalled": stalled, "closing_this_month": closing, "at_risk": at_risk}
