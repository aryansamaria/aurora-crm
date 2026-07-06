"""Authentication service: signup, login, tokens, MFA, verification, reset."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ConflictError, ValidationError
from app.core.security import (
    create_token,
    decode_token,
    generate_backup_codes,
    generate_totp_secret,
    generate_url_token,
    hash_password,
    hash_token,
    totp_provisioning_uri,
    verify_password,
    verify_totp,
)
from app.models.enums import AuditAction
from app.models.identity import OneTimeToken, Organization, RefreshToken, User
from app.schemas.auth import SessionResponse, TokenPair
from app.services.audit import AuditService
from app.services.organization import OrganizationService
from app.utils.email import render_action_email, send_email


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.orgs = OrganizationService(session)
        self.audit = AuditService(session)

    # --- lookups ---------------------------------------------------------
    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower(), User.deleted_at.is_(None))
        return (await self.session.execute(stmt)).scalar_one_or_none()

    # --- one-time tokens -------------------------------------------------
    async def _issue_ott(self, user_id: uuid.UUID, purpose: str, ttl: timedelta) -> str:
        raw = generate_url_token()
        self.session.add(
            OneTimeToken(
                user_id=user_id,
                purpose=purpose,
                token_hash=hash_token(raw),
                expires_at=datetime.now(timezone.utc) + ttl,
            )
        )
        await self.session.flush()
        return raw

    async def _consume_ott(self, raw: str, purpose: str) -> OneTimeToken:
        stmt = select(OneTimeToken).where(
            OneTimeToken.token_hash == hash_token(raw), OneTimeToken.purpose == purpose
        )
        ott = (await self.session.execute(stmt)).scalar_one_or_none()
        if ott is None or ott.consumed_at is not None:
            raise AuthenticationError("Invalid or already used token")
        if ott.expires_at < datetime.now(timezone.utc):
            raise AuthenticationError("Token has expired")
        ott.consumed_at = datetime.now(timezone.utc)
        await self.session.flush()
        return ott

    # --- token pair ------------------------------------------------------
    async def issue_token_pair(
        self,
        user: User,
        organization_id: uuid.UUID | None,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> TokenPair:
        extra = {"org": str(organization_id)} if organization_id else {}
        access = create_token(user.id, "access", extra_claims=extra)

        raw_refresh = generate_url_token()
        self.session.add(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_token(raw_refresh),
                expires_at=datetime.now(timezone.utc)
                + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
                user_agent=user_agent,
                ip_address=ip_address,
            )
        )
        user.last_login_at = datetime.now(timezone.utc)
        await self.session.flush()
        return TokenPair(
            access_token=access,
            refresh_token=raw_refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def refresh_tokens(
        self, raw_refresh: str, *, user_agent: str | None = None, ip_address: str | None = None
    ) -> TokenPair:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh))
        token = (await self.session.execute(stmt)).scalar_one_or_none()
        if token is None or token.revoked_at is not None:
            raise AuthenticationError("Invalid refresh token")
        if token.expires_at < datetime.now(timezone.utc):
            raise AuthenticationError("Refresh token expired")

        user = await self.session.get(User, token.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User inactive")

        # rotate: revoke the used token
        token.revoked_at = datetime.now(timezone.utc)
        await self.session.flush()

        membership = await self.orgs.get_default_membership(user)
        org_id = membership.organization_id if membership else None
        return await self.issue_token_pair(
            user, org_id, user_agent=user_agent, ip_address=ip_address
        )

    async def revoke_refresh_token(self, raw_refresh: str) -> None:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh))
        token = (await self.session.execute(stmt)).scalar_one_or_none()
        if token and token.revoked_at is None:
            token.revoked_at = datetime.now(timezone.utc)
            await self.session.flush()

    # --- signup ----------------------------------------------------------
    async def signup(
        self,
        *,
        email: str,
        password: str,
        full_name: str,
        organization_name: str | None,
        meta: dict | None = None,
    ) -> tuple[User, Organization | None]:
        email = email.lower()
        if await self.get_by_email(email):
            raise ConflictError("An account with this email already exists")

        user = User(
            email=email,
            hashed_password=hash_password(password),
            full_name=full_name,
            is_email_verified=False,
        )
        self.session.add(user)
        await self.session.flush()

        org = None
        if organization_name:
            org = await self.orgs.create_organization(name=organization_name, owner=user)

        await self._send_verification_email(user)
        await self.audit.record(
            action=AuditAction.CREATE,
            actor_id=user.id,
            actor_email=user.email,
            organization_id=org.id if org else None,
            entity_type="user",
            entity_id=user.id,
            summary="User signed up",
            **(meta or {}),
        )
        return user, org

    # --- login -----------------------------------------------------------
    async def authenticate(self, email: str, password: str) -> User:
        user = await self.get_by_email(email.lower())
        if user is None or not user.hashed_password:
            raise AuthenticationError("Invalid email or password")
        if not verify_password(password, user.hashed_password):
            raise AuthenticationError("Invalid email or password")
        if not user.is_active:
            raise AuthenticationError("This account is disabled")
        return user

    async def resolve_login_org(
        self, user: User, requested: uuid.UUID | None
    ) -> uuid.UUID | None:
        orgs = await self.orgs.get_user_organizations(user)
        org_ids = {o.id for o, _ in orgs}
        if requested and requested in org_ids:
            return requested
        membership = await self.orgs.get_default_membership(user)
        return membership.organization_id if membership else None

    def issue_mfa_token(self, user: User) -> str:
        return create_token(user.id, "magic_link", extra_claims={"mfa": True},
                            expires_delta=timedelta(minutes=5))

    async def verify_mfa_token(self, mfa_token: str) -> User:
        try:
            payload = decode_token(mfa_token)
        except Exception as exc:
            raise AuthenticationError("Invalid MFA session") from exc
        if not payload.get("mfa"):
            raise AuthenticationError("Invalid MFA session")
        user = await self.session.get(User, uuid.UUID(payload["sub"]))
        if user is None:
            raise AuthenticationError("User not found")
        return user

    # --- email verification ---------------------------------------------
    async def _send_verification_email(self, user: User) -> None:
        raw = await self._issue_ott(
            user.id, "email_verify", timedelta(hours=settings.EMAIL_VERIFY_TOKEN_EXPIRE_HOURS)
        )
        url = f"{settings.FRONTEND_URL}/verify-email?token={raw}"
        send_email(
            to=user.email,
            subject="Verify your Aurora CRM email",
            html=render_action_email(
                heading="Confirm your email",
                body=f"Welcome, {user.full_name}! Please confirm your email address to secure your account.",
                action_label="Verify email",
                action_url=url,
            ),
        )

    async def resend_verification(self, user: User) -> None:
        if user.is_email_verified:
            raise ValidationError("Email already verified")
        await self._send_verification_email(user)

    async def verify_email(self, token: str) -> User:
        ott = await self._consume_ott(token, "email_verify")
        user = await self.session.get(User, ott.user_id)
        if user is None:
            raise AuthenticationError("User not found")
        user.is_email_verified = True
        await self.session.flush()
        return user

    # --- password reset --------------------------------------------------
    async def request_password_reset(self, email: str) -> None:
        user = await self.get_by_email(email.lower())
        if user is None:
            return  # do not leak account existence
        raw = await self._issue_ott(
            user.id, "password_reset",
            timedelta(hours=settings.PASSWORD_RESET_TOKEN_EXPIRE_HOURS),
        )
        url = f"{settings.FRONTEND_URL}/reset-password?token={raw}"
        send_email(
            to=user.email,
            subject="Reset your Aurora CRM password",
            html=render_action_email(
                heading="Reset your password",
                body="We received a request to reset your password. This link expires shortly.",
                action_label="Reset password",
                action_url=url,
            ),
        )

    async def reset_password(self, token: str, new_password: str) -> User:
        ott = await self._consume_ott(token, "password_reset")
        user = await self.session.get(User, ott.user_id)
        if user is None:
            raise AuthenticationError("User not found")
        user.hashed_password = hash_password(new_password)
        await self._revoke_all_refresh_tokens(user.id)
        await self.session.flush()
        return user

    async def change_password(self, user: User, current: str, new: str) -> None:
        if not user.hashed_password or not verify_password(current, user.hashed_password):
            raise AuthenticationError("Current password is incorrect")
        user.hashed_password = hash_password(new)
        await self.session.flush()

    async def _revoke_all_refresh_tokens(self, user_id: uuid.UUID) -> None:
        stmt = select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
        for token in (await self.session.execute(stmt)).scalars():
            token.revoked_at = datetime.now(timezone.utc)

    # --- magic link ------------------------------------------------------
    async def request_magic_link(self, email: str) -> None:
        user = await self.get_by_email(email.lower())
        if user is None:
            return
        raw = await self._issue_ott(
            user.id, "magic_link", timedelta(minutes=settings.MAGIC_LINK_TOKEN_EXPIRE_MINUTES)
        )
        url = f"{settings.FRONTEND_URL}/magic?token={raw}"
        send_email(
            to=user.email,
            subject="Your Aurora CRM sign-in link",
            html=render_action_email(
                heading="Sign in to Aurora CRM",
                body="Click below to sign in. This link expires in 15 minutes.",
                action_label="Sign in",
                action_url=url,
            ),
        )

    async def consume_magic_link(self, token: str) -> User:
        ott = await self._consume_ott(token, "magic_link")
        user = await self.session.get(User, ott.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User not found or inactive")
        user.is_email_verified = True
        await self.session.flush()
        return user

    # --- MFA / TOTP ------------------------------------------------------
    def setup_mfa(self, user: User) -> tuple[str, str]:
        secret = generate_totp_secret()
        uri = totp_provisioning_uri(secret, user.email)
        return secret, uri

    async def enable_mfa(self, user: User, secret: str, code: str) -> list[str]:
        if not verify_totp(secret, code):
            raise ValidationError("Invalid authentication code")
        codes = generate_backup_codes()
        user.mfa_enabled = True
        user.mfa_secret = secret
        user.mfa_backup_codes = [hash_token(c) for c in codes]
        await self.session.flush()
        return codes

    async def verify_mfa_code(self, user: User, code: str) -> bool:
        if not user.mfa_enabled or not user.mfa_secret:
            return False
        if verify_totp(user.mfa_secret, code):
            return True
        # backup code fallback (single-use)
        hashed = hash_token(code)
        if user.mfa_backup_codes and hashed in user.mfa_backup_codes:
            user.mfa_backup_codes = [c for c in user.mfa_backup_codes if c != hashed]
            await self.session.flush()
            return True
        return False

    async def disable_mfa(self, user: User) -> None:
        user.mfa_enabled = False
        user.mfa_secret = None
        user.mfa_backup_codes = None
        await self.session.flush()

    # --- session ---------------------------------------------------------
    async def build_session(
        self, user: User, active_org_id: uuid.UUID | None
    ) -> SessionResponse:
        from app.api.deps import _resolve_permissions
        from app.schemas.auth import AuthUser, OrgSummary

        orgs = await self.orgs.get_user_organizations(user)
        summaries = [
            OrgSummary(
                id=o.id, name=o.name, slug=o.slug, logo_url=o.logo_url,
                role=(r.name if r else None),
            )
            for o, r in orgs
        ]
        permissions: list[str] = []
        if active_org_id:
            from app.models.identity import Membership

            stmt = select(Membership).where(
                Membership.user_id == user.id,
                Membership.organization_id == active_org_id,
                Membership.deleted_at.is_(None),
            )
            membership = (await self.session.execute(stmt)).scalar_one_or_none()
            permissions = sorted(await _resolve_permissions(self.session, membership))

        return SessionResponse(
            user=AuthUser.model_validate(user),
            organizations=summaries,
            active_organization_id=active_org_id,
            permissions=permissions,
        )
