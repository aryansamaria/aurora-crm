"""Organization, membership, role, and invitation schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import InvitationStatus, MembershipStatus
from app.schemas.common import ORMModel, TimestampedSchema


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    default_currency: str = Field(default="USD", min_length=3, max_length=3)
    timezone: str = "UTC"


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    logo_url: str | None = None
    primary_color: str | None = Field(default=None, max_length=9)
    domain: str | None = None
    default_currency: str | None = Field(default=None, min_length=3, max_length=3)
    timezone: str | None = None


class OrganizationOut(TimestampedSchema):
    name: str
    slug: str
    logo_url: str | None = None
    primary_color: str
    domain: str | None = None
    default_currency: str
    timezone: str
    plan: str
    is_active: bool


class RoleOut(TimestampedSchema):
    name: str
    description: str | None = None
    is_system: bool
    permissions: list[str] = []


class RoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = None
    permissions: list[str] = []


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    description: str | None = None
    permissions: list[str] | None = None


class MemberUser(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    avatar_url: str | None = None


class MembershipOut(TimestampedSchema):
    status: MembershipStatus
    is_default: bool
    user: MemberUser
    role: RoleOut | None = None


class MembershipUpdate(BaseModel):
    role_id: uuid.UUID | None = None
    status: MembershipStatus | None = None


class InvitationCreate(BaseModel):
    email: EmailStr
    role_id: uuid.UUID | None = None


class InvitationOut(TimestampedSchema):
    email: str
    status: InvitationStatus
    role_id: uuid.UUID | None = None
    expires_at: datetime
    accepted_at: datetime | None = None


class AcceptInvitationRequest(BaseModel):
    token: str
    full_name: str | None = Field(default=None, max_length=200)
    password: str | None = Field(default=None, min_length=8, max_length=128)
