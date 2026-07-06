"""Organization management and workspace switching."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import Auth, DbSession, OrgAuth, require_permissions
from app.core.exceptions import PermissionDeniedError
from app.models.enums import MembershipStatus
from app.schemas.auth import TokenPair
from app.schemas.common import MessageResponse
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationOut,
    OrganizationUpdate,
)
from app.services.auth import AuthService
from app.services.organization import OrganizationService

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.post("", response_model=OrganizationOut, status_code=201)
async def create_organization(
    payload: OrganizationCreate, ctx: Auth, db: DbSession
) -> OrganizationOut:
    org = await OrganizationService(db).create_organization(
        name=payload.name,
        owner=ctx.user,
        currency=payload.default_currency,
        timezone=payload.timezone,
    )
    return OrganizationOut.model_validate(org)


@router.get("/current", response_model=OrganizationOut)
async def get_current_organization(ctx: OrgAuth, db: DbSession) -> OrganizationOut:
    org = await OrganizationService(db).get_org(ctx.organization_id)
    return OrganizationOut.model_validate(org)


@router.patch(
    "/current",
    response_model=OrganizationOut,
    dependencies=[require_permissions("org:manage")],
)
async def update_current_organization(
    payload: OrganizationUpdate, ctx: OrgAuth, db: DbSession
) -> OrganizationOut:
    svc = OrganizationService(db)
    org = await svc.get_org(ctx.organization_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(org, field, value)
    await db.flush()
    await db.refresh(org)
    return OrganizationOut.model_validate(org)


@router.post("/{organization_id}/switch", response_model=TokenPair)
async def switch_organization(organization_id: str, ctx: Auth, db: DbSession) -> TokenPair:
    """Issue a fresh token pair scoped to a different organization the user belongs to."""
    import uuid

    svc = AuthService(db)
    orgs = await svc.orgs.get_user_organizations(ctx.user)
    target = uuid.UUID(organization_id)
    if target not in {o.id for o, _ in orgs}:
        raise PermissionDeniedError("You are not a member of this organization")
    return await svc.issue_token_pair(ctx.user, target)


@router.delete(
    "/current",
    response_model=MessageResponse,
    dependencies=[require_permissions("org:manage")],
)
async def delete_current_organization(ctx: OrgAuth, db: DbSession) -> MessageResponse:
    from datetime import datetime, timezone

    svc = OrganizationService(db)
    org = await svc.get_org(ctx.organization_id)
    if org.owner_id != ctx.user.id and not ctx.user.is_superuser:
        raise PermissionDeniedError("Only the owner can delete the organization")
    org.deleted_at = datetime.now(timezone.utc)
    org.is_active = False
    await db.flush()
    return MessageResponse(message="Organization deleted")
