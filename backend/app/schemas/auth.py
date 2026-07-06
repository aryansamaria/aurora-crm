"""Authentication request/response schemas."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    organization_name: str | None = Field(default=None, max_length=200)

    @field_validator("password")
    @classmethod
    def _strong(cls, v: str) -> str:
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("Password must contain both letters and numbers")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    organization_id: uuid.UUID | None = None


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class MfaChallenge(BaseModel):
    mfa_required: bool = True
    mfa_token: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str


class MagicLinkRequest(BaseModel):
    email: EmailStr


class MagicLinkVerify(BaseModel):
    token: str
    organization_id: uuid.UUID | None = None


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg: str


class MfaEnableRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6)


class MfaEnableResponse(BaseModel):
    backup_codes: list[str]


class MfaVerifyRequest(BaseModel):
    mfa_token: str
    code: str
    organization_id: uuid.UUID | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class OrgSummary(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    logo_url: str | None = None
    role: str | None = None


class AuthUser(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    avatar_url: str | None = None
    is_email_verified: bool
    mfa_enabled: bool


class SessionResponse(BaseModel):
    user: AuthUser
    organizations: list[OrgSummary]
    active_organization_id: uuid.UUID | None = None
    permissions: list[str] = []
