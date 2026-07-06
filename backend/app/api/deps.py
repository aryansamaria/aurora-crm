"""FastAPI dependencies: DB session, current user, active org, RBAC guards."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AuthenticationError, PermissionDeniedError
from app.core.permissions import ROLE_PERMISSIONS
from app.core.security import JWTError, decode_token
from app.models.enums import MembershipStatus, SystemRole
from app.models.identity import Membership, Organization, Role, User

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


@dataclass
class AuthContext:
    user: User
    organization_id: uuid.UUID | None
    membership: Membership | None
    permissions: set[str] = field(default_factory=set)

    def require(self, *perms: str) -> None:
        if self.user.is_superuser:
            return
        missing = [p for p in perms if p not in self.permissions]
        if missing:
            raise PermissionDeniedError(
                f"Missing required permission(s): {', '.join(missing)}",
                details={"required": list(perms)},
            )

    def has(self, perm: str) -> bool:
        return self.user.is_superuser or perm in self.permissions


async def _resolve_permissions(
    db: AsyncSession, membership: Membership | None
) -> set[str]:
    if membership is None or membership.role_id is None:
        return set()
    role = await db.get(Role, membership.role_id)
    if role is None:
        return set()
    # System roles derive from the static catalog; custom roles use their granted set.
    try:
        system_role = SystemRole(role.name.lower())
        return set(ROLE_PERMISSIONS.get(system_role, set()))
    except ValueError:
        return {p.key for p in role.permissions}


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Not authenticated")
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except JWTError as exc:
        raise AuthenticationError("Invalid or expired token") from exc

    user = await db.get(User, uuid.UUID(payload["sub"]))
    if user is None or not user.is_active or user.deleted_at is not None:
        raise AuthenticationError("User not found or inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_auth_context(
    db: DbSession,
    user: CurrentUser,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    x_organization_id: Annotated[str | None, Header()] = None,
) -> AuthContext:
    """Resolve the active organization from the token claim or header override."""
    payload = decode_token(credentials.credentials, expected_type="access")  # already validated
    org_id_raw = x_organization_id or payload.get("org")
    if not org_id_raw:
        return AuthContext(user=user, organization_id=None, membership=None)

    try:
        org_id = uuid.UUID(str(org_id_raw))
    except (ValueError, TypeError) as exc:
        raise AuthenticationError("Invalid organization identifier") from exc

    stmt = select(Membership).where(
        Membership.user_id == user.id,
        Membership.organization_id == org_id,
        Membership.status == MembershipStatus.ACTIVE,
        Membership.deleted_at.is_(None),
    )
    membership = (await db.execute(stmt)).scalar_one_or_none()
    if membership is None and not user.is_superuser:
        raise PermissionDeniedError("You are not a member of this organization")

    permissions = await _resolve_permissions(db, membership)
    return AuthContext(
        user=user, organization_id=org_id, membership=membership, permissions=permissions
    )


Auth = Annotated[AuthContext, Depends(get_auth_context)]


async def require_org(ctx: Auth) -> AuthContext:
    """Guard requiring an active organization context."""
    if ctx.organization_id is None:
        raise PermissionDeniedError("An active organization is required for this operation")
    return ctx


OrgAuth = Annotated[AuthContext, Depends(require_org)]


def require_permissions(*perms: str):
    """Dependency factory enforcing one or more permissions.

    Returns a ``Depends`` so it can be used both as a path-operation
    ``dependencies=[...]`` entry and as an injected parameter.
    """

    async def _guard(ctx: OrgAuth) -> AuthContext:
        ctx.require(*perms)
        return ctx

    return Depends(_guard)


async def get_request_meta(request: Request) -> dict[str, str | None]:
    return {
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
    }


RequestMeta = Annotated[dict, Depends(get_request_meta)]
