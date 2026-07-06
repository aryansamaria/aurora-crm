"""Schemas for automation workflows, webhooks, web forms, notifications, filters."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import NotificationType, WorkflowRunStatus, WorkflowTrigger
from app.schemas.common import ORMModel, TimestampedSchema


# --- Workflow ------------------------------------------------------------
class WorkflowBase(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = None
    entity_type: str = Field(min_length=1, max_length=30)
    trigger: WorkflowTrigger
    trigger_config: dict = {}
    conditions: list[dict] = []
    actions: list[dict] = []
    is_active: bool = True


class WorkflowCreate(WorkflowBase):
    pass


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    description: str | None = None
    entity_type: str | None = Field(default=None, max_length=30)
    trigger: WorkflowTrigger | None = None
    trigger_config: dict | None = None
    conditions: list[dict] | None = None
    actions: list[dict] | None = None
    is_active: bool | None = None


class WorkflowOut(TimestampedSchema, WorkflowBase):
    run_count: int = 0
    last_run_at: datetime | None = None


class WorkflowRunOut(ORMModel):
    id: uuid.UUID
    workflow_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    status: WorkflowRunStatus
    log: list = []
    error: str | None = None
    finished_at: datetime | None = None
    created_at: datetime


class WorkflowTestRequest(BaseModel):
    entity_id: uuid.UUID | None = None


class WorkflowTestResult(BaseModel):
    run_id: uuid.UUID
    status: WorkflowRunStatus
    log: list = []


# --- Webhook -------------------------------------------------------------
class WebhookBase(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    target_url: str = Field(min_length=1, max_length=600)
    events: list[str] = []
    is_active: bool = True


class WebhookCreate(WebhookBase):
    pass


class WebhookUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    target_url: str | None = Field(default=None, max_length=600)
    events: list[str] | None = None
    is_active: bool | None = None


class WebhookOut(TimestampedSchema, WebhookBase):
    pass


class WebhookCreateOut(WebhookOut):
    """Returned only on creation so the caller can capture the signing secret."""

    secret: str


class WebhookDeliveryOut(ORMModel):
    id: uuid.UUID
    event: str
    payload: dict = {}
    status_code: int | None = None
    response_body: str | None = None
    success: bool = False
    attempts: int = 0
    created_at: datetime


# --- WebForm -------------------------------------------------------------
class WebFormBase(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    fields: list[dict] = []
    redirect_url: str | None = Field(default=None, max_length=600)
    assign_owner_id: uuid.UUID | None = None
    is_active: bool = True


class WebFormCreate(WebFormBase):
    pass


class WebFormUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    fields: list[dict] | None = None
    redirect_url: str | None = Field(default=None, max_length=600)
    assign_owner_id: uuid.UUID | None = None
    is_active: bool | None = None


class WebFormOut(TimestampedSchema, WebFormBase):
    public_key: str
    submission_count: int = 0


class WebFormSubmitResult(BaseModel):
    submission_id: uuid.UUID
    lead_id: uuid.UUID | None = None
    redirect_url: str | None = None
    message: str = "Thank you for your submission"


# --- Notification --------------------------------------------------------
class NotificationOut(ORMModel):
    id: uuid.UUID
    type: NotificationType
    title: str
    body: str | None = None
    link: str | None = None
    is_read: bool = False
    read_at: datetime | None = None
    meta: dict = {}
    created_at: datetime


class UnreadCountOut(BaseModel):
    unread: int


# --- SavedFilter ---------------------------------------------------------
class SavedFilterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    entity_type: str = Field(min_length=1, max_length=30)
    definition: dict = {}
    is_shared: bool = False


class SavedFilterUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    definition: dict | None = None
    is_shared: bool | None = None


class SavedFilterOut(TimestampedSchema):
    name: str
    entity_type: str
    definition: dict = {}
    is_shared: bool = False
    owner_id: uuid.UUID | None = None


# --- Search --------------------------------------------------------------
class SearchHit(BaseModel):
    id: uuid.UUID
    label: str


class GlobalSearchResult(BaseModel):
    leads: list[SearchHit] = []
    contacts: list[SearchHit] = []
    companies: list[SearchHit] = []
    opportunities: list[SearchHit] = []


# --- Import result -------------------------------------------------------
class ImportResult(BaseModel):
    created: int = 0
    errors: list[dict[str, Any]] = []
