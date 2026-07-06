"""User profile schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import TimestampedSchema


class UserProfile(TimestampedSchema):
    email: str
    full_name: str
    avatar_url: str | None = None
    phone: str | None = None
    job_title: str | None = None
    timezone: str
    locale: str
    is_email_verified: bool
    mfa_enabled: bool


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    avatar_url: str | None = None
    phone: str | None = Field(default=None, max_length=40)
    job_title: str | None = Field(default=None, max_length=120)
    timezone: str | None = None
    locale: str | None = None
