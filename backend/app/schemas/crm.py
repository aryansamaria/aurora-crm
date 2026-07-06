"""CRM core schemas: companies, contacts, leads, pipelines, opportunities, activities, notes, tags."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import (
    ActivityStatus,
    ActivityType,
    LeadSource,
    LeadStatus,
    OpportunityStatus,
    Priority,
)
from app.schemas.common import ORMModel, TimestampedSchema


# --- Company -------------------------------------------------------------
class CompanyBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    domain: str | None = None
    website: str | None = None
    industry: str | None = None
    size: str | None = None
    annual_revenue: Decimal | None = None
    phone: str | None = None
    description: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    linkedin_url: str | None = None
    twitter_url: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict = {}


class CompanyCreate(CompanyBase):
    pass


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    domain: str | None = None
    website: str | None = None
    industry: str | None = None
    size: str | None = None
    annual_revenue: Decimal | None = None
    phone: str | None = None
    description: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    linkedin_url: str | None = None
    twitter_url: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict | None = None


class CompanyOut(TimestampedSchema, CompanyBase):
    contact_count: int | None = None


# --- Contact -------------------------------------------------------------
class ContactBase(BaseModel):
    first_name: str = Field(min_length=1, max_length=120)
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    mobile: str | None = None
    job_title: str | None = None
    department: str | None = None
    company_id: uuid.UUID | None = None
    is_primary: bool = False
    address_line1: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    linkedin_url: str | None = None
    twitter_url: str | None = None
    avatar_url: str | None = None
    description: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict = {}


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    first_name: str | None = Field(default=None, max_length=120)
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    mobile: str | None = None
    job_title: str | None = None
    department: str | None = None
    company_id: uuid.UUID | None = None
    is_primary: bool | None = None
    address_line1: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    linkedin_url: str | None = None
    twitter_url: str | None = None
    avatar_url: str | None = None
    description: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict | None = None


class ContactOut(TimestampedSchema, ContactBase):
    full_name: str | None = None
    company_name: str | None = None


# --- Pipeline & Stage ----------------------------------------------------
class StageBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    probability: int = Field(default=10, ge=0, le=100)
    color: str = "#6366F1"
    is_won: bool = False
    is_lost: bool = False


class StageCreate(StageBase):
    position: int | None = None


class StageUpdate(BaseModel):
    name: str | None = None
    probability: int | None = Field(default=None, ge=0, le=100)
    color: str | None = None
    position: int | None = None
    is_won: bool | None = None
    is_lost: bool | None = None


class StageOut(TimestampedSchema, StageBase):
    pipeline_id: uuid.UUID
    position: int


class PipelineCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    is_default: bool = False


class PipelineUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    is_default: bool | None = None


class PipelineOut(TimestampedSchema):
    name: str
    description: str | None = None
    is_default: bool
    position: int
    stages: list[StageOut] = []


# --- Lead ----------------------------------------------------------------
class LeadBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    company_name: str | None = None
    job_title: str | None = None
    status: LeadStatus = LeadStatus.NEW
    source: LeadSource = LeadSource.OTHER
    priority: Priority = Priority.MEDIUM
    estimated_value: Decimal = Decimal(0)
    currency: str = "USD"
    description: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict = {}


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    title: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    company_name: str | None = None
    job_title: str | None = None
    status: LeadStatus | None = None
    source: LeadSource | None = None
    priority: Priority | None = None
    estimated_value: Decimal | None = None
    currency: str | None = None
    description: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict | None = None


class LeadOut(TimestampedSchema, LeadBase):
    score: int = 0
    converted_at: datetime | None = None
    converted_contact_id: uuid.UUID | None = None
    converted_opportunity_id: uuid.UUID | None = None


class LeadConvertRequest(BaseModel):
    create_opportunity: bool = True
    opportunity_name: str | None = None
    pipeline_id: uuid.UUID | None = None
    amount: Decimal | None = None
    create_company: bool = True


class LeadConvertResult(BaseModel):
    contact_id: uuid.UUID
    company_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None


# --- Opportunity ---------------------------------------------------------
class OpportunityBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    pipeline_id: uuid.UUID
    stage_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    amount: Decimal = Decimal(0)
    currency: str = "USD"
    probability: int = Field(default=10, ge=0, le=100)
    priority: Priority = Priority.MEDIUM
    expected_close_date: date | None = None
    source: LeadSource = LeadSource.OTHER
    description: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict = {}


class OpportunityCreate(OpportunityBase):
    pass


class OpportunityUpdate(BaseModel):
    name: str | None = None
    pipeline_id: uuid.UUID | None = None
    stage_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    amount: Decimal | None = None
    currency: str | None = None
    probability: int | None = Field(default=None, ge=0, le=100)
    priority: Priority | None = None
    expected_close_date: date | None = None
    source: LeadSource | None = None
    description: str | None = None
    owner_id: uuid.UUID | None = None
    custom_fields: dict | None = None


class OpportunityOut(TimestampedSchema, OpportunityBase):
    status: OpportunityStatus
    board_position: int
    expected_revenue: Decimal
    closed_at: datetime | None = None
    lost_reason_id: uuid.UUID | None = None
    win_reason: str | None = None


class MoveOpportunityRequest(BaseModel):
    stage_id: uuid.UUID
    board_position: int = 0


class WinOpportunityRequest(BaseModel):
    win_reason: str | None = None


class LoseOpportunityRequest(BaseModel):
    lost_reason_id: uuid.UUID | None = None
    note: str | None = None


class KanbanCard(ORMModel):
    id: uuid.UUID
    name: str
    amount: Decimal
    currency: str
    probability: int
    expected_revenue: Decimal
    board_position: int
    priority: Priority
    owner_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    expected_close_date: date | None = None


class KanbanColumn(BaseModel):
    stage: StageOut
    cards: list[KanbanCard]
    total_amount: Decimal
    weighted_amount: Decimal
    count: int


class KanbanBoard(BaseModel):
    pipeline: PipelineOut
    columns: list[KanbanColumn]


# --- Activity ------------------------------------------------------------
class ActivityBase(BaseModel):
    type: ActivityType
    subject: str = Field(min_length=1, max_length=255)
    notes: str | None = None
    priority: Priority = Priority.MEDIUM
    due_at: datetime | None = None
    duration_minutes: int | None = None
    location: str | None = None
    related_type: str | None = None
    related_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None


class ActivityCreate(ActivityBase):
    pass


class ActivityUpdate(BaseModel):
    type: ActivityType | None = None
    subject: str | None = None
    notes: str | None = None
    status: ActivityStatus | None = None
    priority: Priority | None = None
    due_at: datetime | None = None
    duration_minutes: int | None = None
    location: str | None = None
    owner_id: uuid.UUID | None = None


class ActivityOut(TimestampedSchema, ActivityBase):
    status: ActivityStatus
    completed_at: datetime | None = None


# --- Note ----------------------------------------------------------------
class NoteCreate(BaseModel):
    body: str = Field(min_length=1)
    related_type: str
    related_id: uuid.UUID
    is_pinned: bool = False


class NoteUpdate(BaseModel):
    body: str | None = None
    is_pinned: bool | None = None


class NoteOut(TimestampedSchema):
    body: str
    is_pinned: bool
    related_type: str
    related_id: uuid.UUID
    owner_id: uuid.UUID | None = None


# --- Tag -----------------------------------------------------------------
class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = "#94A3B8"


class TagUpdate(BaseModel):
    name: str | None = None
    color: str | None = None


class TagOut(TimestampedSchema):
    name: str
    color: str


class TagAssign(BaseModel):
    tag_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID


# --- Timeline ------------------------------------------------------------
class TimelineItem(BaseModel):
    kind: str  # activity | note | audit
    id: uuid.UUID
    timestamp: datetime
    title: str
    body: str | None = None
    meta: dict = {}
