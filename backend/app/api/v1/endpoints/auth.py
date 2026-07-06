"""Authentication endpoints: signup, login, tokens, verification, MFA, magic link."""

from __future__ import annotations

import io

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Request, status

from app.api.deps import Auth, CurrentUser, DbSession, RequestMeta
from app.core.exceptions import AuthenticationError
from app.models.enums import AuditAction
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MagicLinkRequest,
    MagicLinkVerify,
    MfaChallenge,
    MfaEnableRequest,
    MfaEnableResponse,
    MfaSetupResponse,
    MfaVerifyRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SessionResponse,
    SignupRequest,
    TokenPair,
    VerifyEmailRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.organization import AcceptInvitationRequest
from app.services.audit import AuditService
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _qr_svg(uri: str) -> str:
    img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode()


@router.post("/signup", status_code=status.HTTP_201_CREATED, response_model=TokenPair)
async def signup(payload: SignupRequest, db: DbSession, meta: RequestMeta) -> TokenPair:
    svc = AuthService(db)
    user, org = await svc.signup(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        organization_name=payload.organization_name,
        meta=meta,
    )
    org_id = org.id if org else None
    return await svc.issue_token_pair(user, org_id, **meta)


@router.post("/login")
async def login(
    payload: LoginRequest, db: DbSession, meta: RequestMeta
) -> TokenPair | MfaChallenge:
    svc = AuthService(db)
    audit = AuditService(db)
    try:
        user = await svc.authenticate(payload.email, payload.password)
    except AuthenticationError:
        await audit.record(
            action=AuditAction.LOGIN_FAILED,
            actor_email=payload.email.lower(),
            summary="Failed login attempt",
            **meta,
        )
        raise

    if user.mfa_enabled:
        return MfaChallenge(mfa_token=svc.issue_mfa_token(user))

    org_id = await svc.resolve_login_org(user, payload.organization_id)
    await audit.record(
        action=AuditAction.LOGIN,
        actor_id=user.id,
        actor_email=user.email,
        organization_id=org_id,
        summary="User logged in",
        **meta,
    )
    return await svc.issue_token_pair(user, org_id, **meta)


@router.post("/login/mfa", response_model=TokenPair)
async def login_mfa(payload: MfaVerifyRequest, db: DbSession, meta: RequestMeta) -> TokenPair:
    svc = AuthService(db)
    user = await svc.verify_mfa_token(payload.mfa_token)
    if not await svc.verify_mfa_code(user, payload.code):
        raise AuthenticationError("Invalid authentication code")
    org_id = await svc.resolve_login_org(user, payload.organization_id)
    return await svc.issue_token_pair(user, org_id, **meta)


@router.post("/refresh", response_model=TokenPair)
async def refresh(payload: RefreshRequest, db: DbSession, meta: RequestMeta) -> TokenPair:
    return await AuthService(db).refresh_tokens(payload.refresh_token, **meta)


@router.post("/logout", response_model=MessageResponse)
async def logout(payload: RefreshRequest, db: DbSession) -> MessageResponse:
    await AuthService(db).revoke_refresh_token(payload.refresh_token)
    return MessageResponse(message="Logged out")


@router.get("/session", response_model=SessionResponse)
async def get_session(ctx: Auth, db: DbSession) -> SessionResponse:
    return await AuthService(db).build_session(ctx.user, ctx.organization_id)


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(payload: VerifyEmailRequest, db: DbSession) -> MessageResponse:
    await AuthService(db).verify_email(payload.token)
    return MessageResponse(message="Email verified")


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(user: CurrentUser, db: DbSession) -> MessageResponse:
    await AuthService(db).resend_verification(user)
    return MessageResponse(message="Verification email sent")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(payload: ForgotPasswordRequest, db: DbSession) -> MessageResponse:
    await AuthService(db).request_password_reset(payload.email)
    return MessageResponse(message="If the account exists, a reset link has been sent")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(payload: ResetPasswordRequest, db: DbSession) -> MessageResponse:
    await AuthService(db).reset_password(payload.token, payload.new_password)
    return MessageResponse(message="Password reset successful")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest, user: CurrentUser, db: DbSession
) -> MessageResponse:
    await AuthService(db).change_password(user, payload.current_password, payload.new_password)
    return MessageResponse(message="Password changed")


@router.post("/magic-link", response_model=MessageResponse)
async def magic_link(payload: MagicLinkRequest, db: DbSession) -> MessageResponse:
    await AuthService(db).request_magic_link(payload.email)
    return MessageResponse(message="If the account exists, a sign-in link has been sent")


@router.post("/magic-link/verify", response_model=TokenPair)
async def magic_link_verify(
    payload: MagicLinkVerify, db: DbSession, meta: RequestMeta
) -> TokenPair:
    svc = AuthService(db)
    user = await svc.consume_magic_link(payload.token)
    org_id = await svc.resolve_login_org(user, payload.organization_id)
    return await svc.issue_token_pair(user, org_id, **meta)


@router.post("/accept-invite", response_model=TokenPair)
async def accept_invite(
    payload: AcceptInvitationRequest, db: DbSession, meta: RequestMeta
) -> TokenPair:
    from app.services.members import MembersService

    svc = AuthService(db)
    user, invite = await MembersService(db).accept_invitation(
        payload.token, full_name=payload.full_name, password=payload.password
    )
    return await svc.issue_token_pair(user, invite.organization_id, **meta)


@router.post("/mfa/setup", response_model=MfaSetupResponse)
async def mfa_setup(user: CurrentUser, db: DbSession) -> MfaSetupResponse:
    secret, uri = AuthService(db).setup_mfa(user)
    return MfaSetupResponse(secret=secret, otpauth_uri=uri, qr_svg=_qr_svg(uri))


@router.post("/mfa/enable", response_model=MfaEnableResponse)
async def mfa_enable(
    payload: MfaEnableRequest, user: CurrentUser, db: DbSession, request: Request
) -> MfaEnableResponse:
    # The secret is supplied via header from the setup step (never persisted until enabled).
    secret = request.headers.get("x-mfa-secret")
    if not secret:
        raise AuthenticationError("Missing MFA secret; restart setup")
    codes = await AuthService(db).enable_mfa(user, secret, payload.code)
    return MfaEnableResponse(backup_codes=codes)


@router.post("/mfa/disable", response_model=MessageResponse)
async def mfa_disable(user: CurrentUser, db: DbSession) -> MessageResponse:
    await AuthService(db).disable_mfa(user)
    return MessageResponse(message="Two-factor authentication disabled")
