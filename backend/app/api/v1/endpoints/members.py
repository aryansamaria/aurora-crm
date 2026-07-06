"""Members, roles, and invitations management."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.permissions import PERMISSIONS
from app.models.identity import Role
from app.schemas.common import MessageResponse
from app.schemas.organization import (
    InvitationCreate,
    InvitationOut,
    MembershipOut,
    MembershipUpdate,
    RoleCreate,
    RoleOut,
    RoleUpdate,
)
from app.services.members import MembersService
from app.services.organization import OrganizationService

router = APIRouter(tags=["members"])


async def _role_out(db: DbSession, role: Role) -> RoleOut:
    perms = await OrganizationService(db).resolve_permissions_for_role(role)
    return RoleOut(
        id=role.id,
        created_at=role.created_at,
        updated_at=role.updated_at,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        permissions=perms,
    )


# --- permission catalog --------------------------------------------------
@router.get("/permissions", tags=["members"])
async def list_permissions(ctx: OrgAuth) -> list[dict]:
    return [
        {"key": k, "description": v, "category": k.split(":")[0]} for k, v in PERMISSIONS.items()
    ]


# --- members -------------------------------------------------------------
@router.get(
    "/members",
    response_model=list[MembershipOut],
    dependencies=[require_permissions("members:manage")],
)
async def list_members(ctx: OrgAuth, db: DbSession) -> list[MembershipOut]:
    members = await MembersService(db).list_members(ctx.organization_id)
    out = []
    for m in members:
        role_out = await _role_out(db, m.role) if m.role else None
        out.append(
            MembershipOut(
                id=m.id,
                created_at=m.created_at,
                updated_at=m.updated_at,
                status=m.status,
                is_default=m.is_default,
                user=m.user,
                role=role_out,
            )
        )
    return out


@router.patch(
    "/members/{membership_id}",
    response_model=MembershipOut,
    dependencies=[require_permissions("members:manage")],
)
async def update_member(
    membership_id: uuid.UUID, payload: MembershipUpdate, ctx: OrgAuth, db: DbSession
) -> MembershipOut:
    svc = MembersService(db)
    m = await svc.get_membership(ctx.organization_id, membership_id)
    m = await svc.update_membership(m, role_id=payload.role_id, status=payload.status)
    await m.awaitable_attrs.user
    role_out = await _role_out(db, m.role) if m.role else None
    return MembershipOut(
        id=m.id,
        created_at=m.created_at,
        updated_at=m.updated_at,
        status=m.status,
        is_default=m.is_default,
        user=m.user,
        role=role_out,
    )


@router.delete(
    "/members/{membership_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("members:manage")],
)
async def remove_member(membership_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    svc = MembersService(db)
    m = await svc.get_membership(ctx.organization_id, membership_id)
    await svc.remove_member(m)
    return MessageResponse(message="Member removed")


# --- roles ---------------------------------------------------------------
@router.get("/roles", response_model=list[RoleOut])
async def list_roles(ctx: OrgAuth, db: DbSession) -> list[RoleOut]:
    roles = await MembersService(db).list_roles(ctx.organization_id)
    return [await _role_out(db, r) for r in roles]


@router.post(
    "/roles",
    response_model=RoleOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("roles:manage")],
)
async def create_role(payload: RoleCreate, ctx: OrgAuth, db: DbSession) -> RoleOut:
    role = await MembersService(db).create_role(
        ctx.organization_id,
        name=payload.name,
        description=payload.description,
        permissions=payload.permissions,
    )
    return await _role_out(db, role)


@router.patch(
    "/roles/{role_id}",
    response_model=RoleOut,
    dependencies=[require_permissions("roles:manage")],
)
async def update_role(
    role_id: uuid.UUID, payload: RoleUpdate, ctx: OrgAuth, db: DbSession
) -> RoleOut:
    svc = MembersService(db)
    role = await svc.get_role(ctx.organization_id, role_id)
    role = await svc.update_role(
        role, name=payload.name, description=payload.description, permissions=payload.permissions
    )
    return await _role_out(db, role)


@router.delete(
    "/roles/{role_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("roles:manage")],
)
async def delete_role(role_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    svc = MembersService(db)
    role = await svc.get_role(ctx.organization_id, role_id)
    await svc.delete_role(role)
    return MessageResponse(message="Role deleted")


# --- invitations ---------------------------------------------------------
@router.get(
    "/invitations",
    response_model=list[InvitationOut],
    dependencies=[require_permissions("members:manage")],
)
async def list_invitations(ctx: OrgAuth, db: DbSession) -> list[InvitationOut]:
    invites = await MembersService(db).list_invitations(ctx.organization_id)
    return [InvitationOut.model_validate(i) for i in invites]


@router.post(
    "/invitations",
    response_model=InvitationOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("members:manage")],
)
async def create_invitation(
    payload: InvitationCreate, ctx: OrgAuth, db: DbSession
) -> InvitationOut:
    org = await OrganizationService(db).get_org(ctx.organization_id)
    invite, _ = await MembersService(db).invite(
        ctx.organization_id,
        email=payload.email,
        role_id=payload.role_id,
        invited_by=ctx.user,
        org_name=org.name,
    )
    return InvitationOut.model_validate(invite)


@router.delete(
    "/invitations/{invitation_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("members:manage")],
)
async def revoke_invitation(
    invitation_id: uuid.UUID, ctx: OrgAuth, db: DbSession
) -> MessageResponse:
    await MembersService(db).revoke_invitation(ctx.organization_id, invitation_id)
    return MessageResponse(message="Invitation revoked")
