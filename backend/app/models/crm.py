"""Core CRM entities: companies, contacts, leads, pipelines, opportunities, activities."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDMixin
from app.models.enums import (
    ActivityStatus,
    ActivityType,
    LeadSource,
    LeadStatus,
    OpportunityStatus,
    Priority,
)
from app.models.mixins import OrgScopedMixin, OwnedMixin


class Company(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "companies"
    __table_args__ = (Index("ix_companies_org_name", "organization_id", "name"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    size: Mapped[str | None] = mapped_column(String(40), nullable=True)
    annual_revenue: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # address
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)

    linkedin_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    twitter_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    custom_fields: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    contacts: Mapped[list["Contact"]] = relationship(back_populates="company")


class Contact(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "contacts"
    __table_args__ = (
        Index("ix_contacts_org_email", "organization_id", "email"),
        Index("ix_contacts_org_name", "organization_id", "last_name", "first_name"),
    )

    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    mobile: Mapped[str | None] = mapped_column(String(40), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)

    linkedin_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    twitter_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    custom_fields: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    company: Mapped["Company | None"] = relationship(back_populates="contacts")

    @property
    def full_name(self) -> str:
        return " ".join(filter(None, [self.first_name, self.last_name]))


class Pipeline(Base, OrgScopedMixin):
    __tablename__ = "pipelines"
    __table_args__ = (UniqueConstraint("organization_id", "name", name="pipelines_org_name"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    stages: Mapped[list["Stage"]] = relationship(
        back_populates="pipeline",
        cascade="all, delete-orphan",
        order_by="Stage.position",
        lazy="selectin",
    )


class Stage(Base, OrgScopedMixin):
    __tablename__ = "stages"

    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("pipelines.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    probability: Mapped[int] = mapped_column(Integer, default=10, nullable=False)  # 0-100
    color: Mapped[str] = mapped_column(String(9), default="#6366F1", nullable=False)
    is_won: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_lost: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    pipeline: Mapped["Pipeline"] = relationship(back_populates="stages")


class LostReason(Base, OrgScopedMixin):
    __tablename__ = "lost_reasons"
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Lead(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "leads"
    __table_args__ = (
        Index("ix_leads_org_status", "organization_id", "status"),
        Index("ix_leads_org_owner", "organization_id", "owner_id"),
    )

    # denormalized contact/company snapshot (leads pre-conversion)
    first_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(120), nullable=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[LeadStatus] = mapped_column(String(20), default=LeadStatus.NEW, nullable=False)
    source: Mapped[LeadSource] = mapped_column(String(30), default=LeadSource.OTHER, nullable=False)
    priority: Mapped[Priority] = mapped_column(String(10), default=Priority.MEDIUM, nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # conversion links
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    converted_contact_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True
    )
    converted_opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True
    )
    custom_fields: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)


class Opportunity(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "opportunities"
    __table_args__ = (
        Index("ix_opps_org_stage", "organization_id", "stage_id"),
        Index("ix_opps_org_status", "organization_id", "status"),
        Index("ix_opps_pipeline_stage_pos", "pipeline_id", "stage_id", "board_position"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("pipelines.id", ondelete="RESTRICT"), index=True
    )
    stage_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("stages.id", ondelete="RESTRICT"), index=True
    )
    board_position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    probability: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    status: Mapped[OpportunityStatus] = mapped_column(
        String(10), default=OpportunityStatus.OPEN, nullable=False
    )
    priority: Mapped[Priority] = mapped_column(String(10), default=Priority.MEDIUM, nullable=False)
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[LeadSource] = mapped_column(String(30), default=LeadSource.OTHER, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    lost_reason_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("lost_reasons.id", ondelete="SET NULL"), nullable=True
    )
    win_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    custom_fields: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    stage: Mapped["Stage"] = relationship(lazy="selectin")

    @property
    def expected_revenue(self) -> Decimal:
        return (self.amount or Decimal(0)) * Decimal(self.probability) / Decimal(100)


class Activity(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "activities"
    __table_args__ = (
        Index("ix_activities_org_due", "organization_id", "due_at"),
        Index("ix_activities_related", "related_type", "related_id"),
        Index("ix_activities_owner_status", "owner_id", "status"),
    )

    type: Mapped[ActivityType] = mapped_column(String(20), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ActivityStatus] = mapped_column(
        String(20), default=ActivityStatus.PLANNED, nullable=False
    )
    priority: Mapped[Priority] = mapped_column(String(10), default=Priority.MEDIUM, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # polymorphic relation to lead/contact/company/opportunity
    related_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    related_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    # convenience typed FKs used for eager joins in timelines
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=True
    )
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("opportunities.id", ondelete="CASCADE"), nullable=True
    )
