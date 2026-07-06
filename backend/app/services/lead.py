"""Lead business logic: conversion to contact/company/opportunity, and scoring."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.crm import Company, Contact, Lead, Opportunity, Pipeline, Stage
from app.models.enums import LeadStatus, Priority


class LeadService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, org_id: uuid.UUID, lead_id: uuid.UUID) -> Lead:
        lead = await self.session.get(Lead, lead_id)
        if lead is None or lead.organization_id != org_id or lead.deleted_at is not None:
            raise NotFoundError("Lead not found")
        return lead

    def score_lead(self, lead: Lead) -> int:
        """Deterministic heuristic 0-100 lead score based on completeness & signals."""
        score = 0
        if lead.email:
            score += 20
        if lead.phone:
            score += 15
        if lead.company_name:
            score += 10
        if lead.job_title:
            score += 10
        if lead.estimated_value and lead.estimated_value > 0:
            score += min(20, int(lead.estimated_value / Decimal(1000)))
        score += {Priority.LOW: 0, Priority.MEDIUM: 5, Priority.HIGH: 12, Priority.URGENT: 20}[
            lead.priority
        ]
        if lead.status == LeadStatus.QUALIFIED:
            score += 15
        elif lead.status == LeadStatus.CONTACTED:
            score += 8
        return max(0, min(100, score))

    async def rescore(self, lead: Lead) -> Lead:
        lead.score = self.score_lead(lead)
        await self.session.flush()
        return lead

    async def convert(
        self,
        lead: Lead,
        *,
        create_opportunity: bool,
        opportunity_name: str | None,
        pipeline_id: uuid.UUID | None,
        amount: Decimal | None,
        create_company: bool,
        actor_id: uuid.UUID,
    ) -> tuple[Contact, Company | None, Opportunity | None]:
        if lead.converted_at is not None:
            raise ConflictError("Lead has already been converted")

        company: Company | None = None
        if create_company and lead.company_name:
            company = await self.session.scalar(
                select(Company).where(
                    Company.organization_id == lead.organization_id,
                    Company.name == lead.company_name,
                    Company.deleted_at.is_(None),
                )
            )
            if company is None:
                company = Company(
                    organization_id=lead.organization_id,
                    name=lead.company_name,
                    owner_id=lead.owner_id or actor_id,
                    created_by_id=actor_id,
                )
                self.session.add(company)
                await self.session.flush()

        contact = Contact(
            organization_id=lead.organization_id,
            first_name=lead.first_name or lead.title,
            last_name=lead.last_name,
            email=lead.email,
            phone=lead.phone,
            job_title=lead.job_title,
            company_id=company.id if company else None,
            owner_id=lead.owner_id or actor_id,
            created_by_id=actor_id,
        )
        self.session.add(contact)
        await self.session.flush()

        opportunity: Opportunity | None = None
        if create_opportunity:
            pipeline = await self._resolve_pipeline(lead.organization_id, pipeline_id)
            first_stage = await self._first_stage(pipeline.id)
            opportunity = Opportunity(
                organization_id=lead.organization_id,
                name=opportunity_name or lead.title,
                pipeline_id=pipeline.id,
                stage_id=first_stage.id,
                probability=first_stage.probability,
                contact_id=contact.id,
                company_id=company.id if company else None,
                amount=amount if amount is not None else lead.estimated_value,
                currency=lead.currency,
                source=lead.source,
                owner_id=lead.owner_id or actor_id,
                created_by_id=actor_id,
            )
            self.session.add(opportunity)
            await self.session.flush()

        lead.status = LeadStatus.CONVERTED
        lead.converted_at = datetime.now(timezone.utc)
        lead.converted_contact_id = contact.id
        lead.converted_opportunity_id = opportunity.id if opportunity else None
        await self.session.flush()
        return contact, company, opportunity

    async def _resolve_pipeline(
        self, org_id: uuid.UUID, pipeline_id: uuid.UUID | None
    ) -> Pipeline:
        if pipeline_id:
            pipeline = await self.session.get(Pipeline, pipeline_id)
            if pipeline and pipeline.organization_id == org_id:
                return pipeline
        pipeline = await self.session.scalar(
            select(Pipeline)
            .where(Pipeline.organization_id == org_id, Pipeline.deleted_at.is_(None))
            .order_by(Pipeline.is_default.desc(), Pipeline.position)
        )
        if pipeline is None:
            raise NotFoundError("No pipeline configured")
        return pipeline

    async def _first_stage(self, pipeline_id: uuid.UUID) -> Stage:
        stage = await self.session.scalar(
            select(Stage)
            .where(Stage.pipeline_id == pipeline_id, Stage.deleted_at.is_(None))
            .order_by(Stage.position)
        )
        if stage is None:
            raise NotFoundError("Pipeline has no stages")
        return stage
