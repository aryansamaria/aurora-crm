"""AI-assist helpers — deterministic, dependency-free heuristics.

IMPORTANT: nothing here calls an external LLM/API. Every function is a
transparent, rule-based approximation ("honest heuristics"). They exist to give
useful, explainable defaults for drafting, summarizing, scoring, and next-best
actions without incurring model cost or non-determinism.
"""

from __future__ import annotations

import re
import uuid
from collections import Counter
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crm import Lead, Opportunity
from app.models.enums import LeadStatus, OpportunityStatus, Priority
from app.services.lead import LeadService

_STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "but",
    "to",
    "of",
    "in",
    "on",
    "for",
    "with",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "at",
    "by",
    "this",
    "that",
    "it",
    "as",
    "we",
    "our",
    "you",
    "your",
    "they",
    "their",
    "i",
    "he",
    "she",
    "will",
    "would",
    "should",
    "can",
    "could",
    "have",
    "has",
    "had",
    "not",
    "so",
    "if",
}
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]+")


class AIAssistService:
    """Heuristic assistant. ``session`` is only needed for DB-backed methods."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        self.session = session

    # -- Email drafting (template based) ---------------------------------
    @staticmethod
    def draft_email(context: dict) -> dict:
        """Return a template-based outreach/follow-up email. Heuristic only."""
        name = (context.get("contact_name") or "there").strip()
        first = name.split()[0] if name and name != "there" else "there"
        company = (context.get("company") or "").strip()
        opportunity = (context.get("opportunity") or "").strip()
        sender = (context.get("sender_name") or "The Team").strip()
        purpose = (context.get("purpose") or "follow_up").strip()

        company_clause = f" at {company}" if company else ""
        opp_clause = f" regarding {opportunity}" if opportunity else ""

        templates = {
            "outreach": (
                f"Introducing how we can help{company_clause}",
                f"Hi {first},\n\n"
                f"I'm reaching out{company_clause} because I believe we can help your "
                f"team hit its goals faster. Would you be open to a short call this week "
                f"to explore whether there's a fit?\n\n"
                f"Best regards,\n{sender}",
            ),
            "follow_up": (
                f"Following up{opp_clause}",
                f"Hi {first},\n\n"
                f"I wanted to follow up{opp_clause} and see if you had any questions. "
                f"I'm happy to walk through next steps whenever works for you.\n\n"
                f"Best regards,\n{sender}",
            ),
            "proposal": (
                f"Proposal{opp_clause}",
                f"Hi {first},\n\n"
                f"Thank you for your time. As discussed, I've prepared a proposal"
                f"{opp_clause}. I'd love to get your feedback and align on timing.\n\n"
                f"Best regards,\n{sender}",
            ),
            "check_in": (
                f"Quick check-in{company_clause}",
                f"Hi {first},\n\n"
                f"Just checking in{company_clause} to make sure everything is on track. "
                f"Let me know if there's anything I can help with.\n\n"
                f"Best regards,\n{sender}",
            ),
        }
        subject, body = templates.get(purpose, templates["follow_up"])
        return {"subject": subject, "body": body}

    # -- Extractive note summary -----------------------------------------
    @staticmethod
    def summarize_notes(texts: list[str]) -> str:
        """Extractive summary: lead sentences + most frequent key phrases."""
        joined = " ".join(t.strip() for t in texts if t and t.strip())
        if not joined:
            return "No notes to summarize."

        sentences = [s.strip() for s in _SENTENCE_SPLIT.split(joined) if s.strip()]
        lead = sentences[:3]

        words = [w.lower() for w in _WORD.findall(joined)]
        keywords = [w for w in words if w not in _STOPWORDS and len(w) > 2]
        top = [w for w, _ in Counter(keywords).most_common(6)]

        summary = " ".join(lead)
        if top:
            summary += f"\n\nKey themes: {', '.join(top)}."
        return summary

    # -- Lead score explanation ------------------------------------------
    def lead_score_explanation(self, lead: Lead) -> dict:
        """Reuse LeadService.score_lead and explain each contributing factor."""
        score = LeadService(self.session).score_lead(lead)
        factors: list[dict] = []

        def add(label: str, points: int) -> None:
            if points:
                factors.append({"label": label, "points": points})

        add("Has email", 20 if lead.email else 0)
        add("Has phone", 15 if lead.phone else 0)
        add("Has company", 10 if lead.company_name else 0)
        add("Has job title", 10 if lead.job_title else 0)
        if lead.estimated_value and lead.estimated_value > 0:
            add(
                "Estimated value",
                min(20, int(lead.estimated_value / Decimal(1000))),
            )
        add(
            "Priority",
            {Priority.LOW: 0, Priority.MEDIUM: 5, Priority.HIGH: 12, Priority.URGENT: 20}[
                lead.priority
            ],
        )
        if lead.status == LeadStatus.QUALIFIED:
            add("Qualified status", 15)
        elif lead.status == LeadStatus.CONTACTED:
            add("Contacted status", 8)

        return {"score": score, "factors": factors}

    # -- Forecast prediction ---------------------------------------------
    async def forecast_prediction(self, org_id: uuid.UUID) -> dict:
        """Simple weighted projection + trend from won history. Heuristic."""
        assert self.session is not None, "forecast_prediction requires a DB session"

        weighted = (
            await self.session.execute(
                select(
                    func.coalesce(func.sum(Opportunity.amount * Opportunity.probability / 100), 0)
                ).where(
                    Opportunity.organization_id == org_id,
                    Opportunity.deleted_at.is_(None),
                    Opportunity.status == OpportunityStatus.OPEN,
                )
            )
        ).scalar_one()
        weighted_open = float(weighted)

        # Trend: average monthly won amount over the last ~6 months of history.
        month_col = func.date_trunc("month", Opportunity.closed_at)
        monthly = (
            (
                await self.session.execute(
                    select(func.coalesce(func.sum(Opportunity.amount), 0))
                    .where(
                        Opportunity.organization_id == org_id,
                        Opportunity.deleted_at.is_(None),
                        Opportunity.status == OpportunityStatus.WON,
                        Opportunity.closed_at.is_not(None),
                    )
                    .group_by(month_col)
                )
            )
            .scalars()
            .all()
        )
        trend_avg = float(sum(monthly) / len(monthly)) if monthly else 0.0

        projected = round(weighted_open + trend_avg, 2)
        if not monthly:
            note = (
                "Heuristic projection from weighted open pipeline only; "
                "no closed-won history yet to establish a trend."
            )
        else:
            note = (
                f"Heuristic projection = weighted open pipeline "
                f"(sum of amount x probability) plus the average monthly "
                f"closed-won amount across {len(monthly)} month(s) of history."
            )
        return {
            "projected": projected,
            "weighted_open": round(weighted_open, 2),
            "trend_monthly_avg": round(trend_avg, 2),
            "confidence_note": note,
        }

    # -- Next best action -------------------------------------------------
    @staticmethod
    def next_best_action(summary: dict) -> str:
        """Rule-based next-best-action recommendation from an entity summary."""
        entity = (summary.get("entity_type") or "opportunity").lower()
        status = (summary.get("status") or "").lower()
        days = summary.get("days_since_touch")
        has_open_activity = summary.get("has_open_activity")

        if entity == "lead":
            if status in ("new", ""):
                return "Qualify this lead: confirm budget, authority, need, and timeline."
            if status == "contacted":
                return "Send a follow-up and propose a discovery call to advance qualification."
            if status == "qualified":
                return "Convert this lead to an opportunity and attach it to a pipeline."
            return "Review the lead status and decide whether to nurture or disqualify."

        if entity == "activity":
            return "Complete or reschedule this activity, then log the outcome."

        if entity == "contact":
            return "Log recent interactions and confirm this contact's role in the deal."

        # opportunity (default)
        if status == "won":
            return "Kick off onboarding and identify expansion opportunities."
        if status == "lost":
            return "Record the loss reason and schedule a re-engagement in the future."
        if isinstance(days, int) and days >= 14:
            return "This deal has stalled — reach out to the champion to re-establish momentum."
        if has_open_activity is False:
            return "No open activity — schedule the next step (call or meeting) to keep it moving."
        return "Advance the deal to the next stage and confirm the expected close date."
