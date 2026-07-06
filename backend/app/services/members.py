"""Membership, role, and invitation management."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import ALL_PERMISSIONS
from app.core.security import generate_url_token, hash_password, hash_token
from app.models.enums import InvitationStatus, MembershipStatus
from app.models.identity import Invitation, Membership, Permission, Role, User
from app.utils.email import render_action_email, send_email


class MembersService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # --- roles -----------------------------------------------------------
    async def list_roles(self, org_id: uuid.UUID) -> list[Role]:
        stmt = (
            select(Role)
            .where(Role.organization_id == org_id)
            .order_by(Role.is_system.desc(), Role.name)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_role(self, org_id: uuid.UUID, role_id: uuid.UUID) -> Role:
        role = await self.session.get(Role, role_id)
        if role is None or role.organization_id != org_id:
            raise NotFoundError("Role not found")
        return role

    async def _permissions_from_keys(self, keys: list[str]) -> list[Permission]:
        invalid = set(keys) - ALL_PERMISSIONS
        if invalid:
            raise ValidationError(f"Unknown permissions: {', '.join(sorted(invalid))}")
        if not keys:
            return []
        stmt = select(Permission).where(Permission.key.in_(keys))
        found = list((await self.session.execute(stmt)).scalars().all())
        # Auto-provision any catalog permissions missing from the table.
        existing = {p.key for p in found}
        from app.core.permissions import PERMISSIONS

        for key in set(keys) - existing:
            p = Permission(key=key, description=PERMISSIONS.get(key, key))
            self.session.add(p)
            found.append(p)
        await self.session.flush()
        return found

    async def create_role(
        self, org_id: uuid.UUID, *, name: str, description: str | None, permissions: list[str]
    ) -> Role:
        existing = await self.session.scalar(
            select(Role).where(Role.organization_id == org_id, Role.name == name)
        )
        if existing:
            raise ConflictError("A role with this name already exists")
        role = Role(organization_id=org_id, name=name, description=description, is_system=False)
        role.permissions = await self._permissions_from_keys(permissions)
        self.session.add(role)
        await self.session.flush()
        return role

    async def update_role(
        self,
        role: Role,
        *,
        name: str | None,
        description: str | None,
        permissions: list[str] | None,
    ) -> Role:
        if role.is_system:
            raise ValidationError("System roles cannot be modified")
        if name is not None:
            role.name = name
        if description is not None:
            role.description = description
        if permissions is not None:
            role.permissions = await self._permissions_from_keys(permissions)
        await self.session.flush()
        return role

    async def delete_role(self, role: Role) -> None:
        if role.is_system:
            raise ValidationError("System roles cannot be deleted")
        in_use = await self.session.scalar(
            select(Membership).where(Membership.role_id == role.id).limit(1)
        )
        if in_use:
            raise ConflictError("Role is assigned to members and cannot be deleted")
        await self.session.delete(role)
        await self.session.flush()

    # --- memberships -----------------------------------------------------
    async def list_members(self, org_id: uuid.UUID) -> list[Membership]:
        stmt = (
            select(Membership)
            .where(Membership.organization_id == org_id, Membership.deleted_at.is_(None))
            .order_by(Membership.created_at)
        )
        result = await self.session.execute(stmt)
        members = list(result.scalars().all())
        for m in members:
            await m.awaitable_attrs.user
        return members

    async def get_membership(self, org_id: uuid.UUID, membership_id: uuid.UUID) -> Membership:
        m = await self.session.get(Membership, membership_id)
        if m is None or m.organization_id != org_id or m.deleted_at is not None:
            raise NotFoundError("Member not found")
        return m

    async def update_membership(
        self, membership: Membership, *, role_id: uuid.UUID | None, status: MembershipStatus | None
    ) -> Membership:
        if role_id is not None:
            role = await self.session.get(Role, role_id)
            if role is None or role.organization_id != membership.organization_id:
                raise ValidationError("Invalid role")
            membership.role_id = role_id
        if status is not None:
            membership.status = status
        await self.session.flush()
        return membership

    async def remove_member(self, membership: Membership) -> None:
        membership.deleted_at = datetime.now(UTC)
        await self.session.flush()

    # --- invitations -----------------------------------------------------
    async def invite(
        self,
        org_id: uuid.UUID,
        *,
        email: str,
        role_id: uuid.UUID | None,
        invited_by: User,
        org_name: str,
    ) -> tuple[Invitation, str]:
        email = email.lower()
        # already a member?
        existing_member = await self.session.scalar(
            select(Membership)
            .join(User, User.id == Membership.user_id)
            .where(
                Membership.organization_id == org_id,
                User.email == email,
                Membership.deleted_at.is_(None),
            )
        )
        if existing_member:
            raise ConflictError("This person is already a member")

        # revoke any prior pending invite
        prior = await self.session.scalar(
            select(Invitation).where(
                Invitation.organization_id == org_id,
                Invitation.email == email,
                Invitation.status == InvitationStatus.PENDING,
            )
        )
        if prior:
            prior.status = InvitationStatus.REVOKED

        raw = generate_url_token()
        invite = Invitation(
            organization_id=org_id,
            email=email,
            role_id=role_id,
            token_hash=hash_token(raw),
            invited_by_id=invited_by.id,
            expires_at=datetime.now(UTC) + timedelta(days=settings.INVITE_TOKEN_EXPIRE_DAYS),
        )
        self.session.add(invite)
        await self.session.flush()

        url = f"{settings.FRONTEND_URL}/accept-invite?token={raw}"
        send_email(
            to=email,
            subject=f"You've been invited to {org_name} on Aurora CRM",
            html=render_action_email(
                heading=f"Join {org_name}",
                body=f"{invited_by.full_name} invited you to collaborate on Aurora CRM.",
                action_label="Accept invitation",
                action_url=url,
            ),
        )
        return invite, raw

    async def list_invitations(self, org_id: uuid.UUID) -> list[Invitation]:
        stmt = (
            select(Invitation)
            .where(
                Invitation.organization_id == org_id,
                Invitation.status == InvitationStatus.PENDING,
            )
            .order_by(Invitation.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def revoke_invitation(self, org_id: uuid.UUID, invitation_id: uuid.UUID) -> None:
        inv = await self.session.get(Invitation, invitation_id)
        if inv is None or inv.organization_id != org_id:
            raise NotFoundError("Invitation not found")
        inv.status = InvitationStatus.REVOKED
        await self.session.flush()

    async def accept_invitation(
        self, token: str, *, full_name: str | None, password: str | None
    ) -> tuple[User, Invitation]:
        inv = await self.session.scalar(
            select(Invitation).where(Invitation.token_hash == hash_token(token))
        )
        if inv is None or inv.status != InvitationStatus.PENDING:
            raise ValidationError("Invalid or expired invitation")
        if inv.expires_at < datetime.now(UTC):
            inv.status = InvitationStatus.EXPIRED
            await self.session.flush()
            raise ValidationError("This invitation has expired")

        user = await self.session.scalar(
            select(User).where(User.email == inv.email, User.deleted_at.is_(None))
        )
        if user is None:
            if not password or not full_name:
                raise ValidationError("Name and password are required to create your account")
            user = User(
                email=inv.email,
                full_name=full_name,
                hashed_password=hash_password(password),
                is_email_verified=True,
            )
            self.session.add(user)
            await self.session.flush()

        # link membership (reactivate if previously removed)
        membership = await self.session.scalar(
            select(Membership).where(
                Membership.organization_id == inv.organization_id,
                Membership.user_id == user.id,
            )
        )
        role_id = inv.role_id
        if role_id is None:
            from app.models.enums import SystemRole

            role_id = await self.session.scalar(
                select(Role.id).where(
                    Role.organization_id == inv.organization_id,
                    Role.name == SystemRole.MEMBER.value,
                )
            )
        if membership is None:
            membership = Membership(
                organization_id=inv.organization_id,
                user_id=user.id,
                role_id=role_id,
                status=MembershipStatus.ACTIVE,
            )
            self.session.add(membership)
        else:
            membership.status = MembershipStatus.ACTIVE
            membership.deleted_at = None
            membership.role_id = role_id

        inv.status = InvitationStatus.ACCEPTED
        inv.accepted_at = datetime.now(UTC)
        await self.session.flush()
        return user, inv
