"""Organization provisioning and membership management."""
from __future__ import annotations

import uuid

from slugify import slugify
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.permissions import ROLE_DESCRIPTIONS, ROLE_PERMISSIONS
from app.models.crm import LostReason, Pipeline, Stage
from app.models.enums import MembershipStatus, SystemRole
from app.models.identity import Membership, Organization, Role, User

# (name, probability, color, is_won, is_lost)
DEFAULT_STAGES = [
    ("New", 10, "#94A3B8", False, False),
    ("Qualified", 25, "#6366F1", False, False),
    ("Proposition", 50, "#8B5CF6", False, False),
    ("Negotiation", 75, "#F59E0B", False, False),
    ("Won", 100, "#10B981", True, False),
    ("Lost", 0, "#EF4444", False, True),
]

DEFAULT_LOST_REASONS = [
    "Too expensive",
    "Chose competitor",
    "No budget",
    "Bad timing",
    "No response",
    "Not a fit",
]


class OrganizationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _unique_slug(self, name: str) -> str:
        base = slugify(name)[:100] or "org"
        slug = base
        i = 1
        while await self.session.scalar(
            select(func.count()).select_from(Organization).where(Organization.slug == slug)
        ):
            i += 1
            slug = f"{base}-{i}"
        return slug

    async def create_organization(
        self, *, name: str, owner: User, currency: str = "USD", timezone: str = "UTC"
    ) -> Organization:
        org = Organization(
            name=name,
            slug=await self._unique_slug(name),
            owner_id=owner.id,
            default_currency=currency,
            timezone=timezone,
        )
        self.session.add(org)
        await self.session.flush()

        roles = await self._seed_roles(org.id)
        await self._seed_pipeline(org.id)
        await self._seed_lost_reasons(org.id)

        membership = Membership(
            organization_id=org.id,
            user_id=owner.id,
            role_id=roles[SystemRole.OWNER].id,
            status=MembershipStatus.ACTIVE,
            is_default=True,
        )
        self.session.add(membership)
        await self.session.flush()
        return org

    async def _seed_roles(self, org_id: uuid.UUID) -> dict[SystemRole, Role]:
        roles: dict[SystemRole, Role] = {}
        for system_role in SystemRole:
            role = Role(
                organization_id=org_id,
                name=system_role.value,
                description=ROLE_DESCRIPTIONS[system_role],
                is_system=True,
            )
            self.session.add(role)
            roles[system_role] = role
        await self.session.flush()
        return roles

    async def _seed_pipeline(self, org_id: uuid.UUID) -> Pipeline:
        pipeline = Pipeline(
            organization_id=org_id, name="Sales Pipeline", is_default=True, position=0
        )
        self.session.add(pipeline)
        await self.session.flush()
        for pos, (name, prob, color, won, lost) in enumerate(DEFAULT_STAGES):
            self.session.add(
                Stage(
                    organization_id=org_id,
                    pipeline_id=pipeline.id,
                    name=name,
                    position=pos,
                    probability=prob,
                    color=color,
                    is_won=won,
                    is_lost=lost,
                )
            )
        await self.session.flush()
        return pipeline

    async def _seed_lost_reasons(self, org_id: uuid.UUID) -> None:
        for reason in DEFAULT_LOST_REASONS:
            self.session.add(LostReason(organization_id=org_id, name=reason))
        await self.session.flush()

    async def resolve_permissions_for_role(self, role: Role) -> list[str]:
        try:
            system_role = SystemRole(role.name.lower())
            return sorted(ROLE_PERMISSIONS.get(system_role, set()))
        except ValueError:
            return sorted(p.key for p in role.permissions)

    async def get_user_organizations(self, user: User) -> list[tuple[Organization, Role | None]]:
        stmt = (
            select(Organization, Role)
            .join(Membership, Membership.organization_id == Organization.id)
            .outerjoin(Role, Role.id == Membership.role_id)
            .where(
                Membership.user_id == user.id,
                Membership.status == MembershipStatus.ACTIVE,
                Membership.deleted_at.is_(None),
                Organization.deleted_at.is_(None),
            )
            .order_by(Organization.created_at)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row[0], row[1]) for row in rows]

    async def get_default_membership(self, user: User) -> Membership | None:
        stmt = (
            select(Membership)
            .where(
                Membership.user_id == user.id,
                Membership.status == MembershipStatus.ACTIVE,
                Membership.deleted_at.is_(None),
            )
            .order_by(Membership.is_default.desc(), Membership.created_at)
        )
        return (await self.session.execute(stmt)).scalars().first()

    async def get_org(self, org_id: uuid.UUID) -> Organization:
        org = await self.session.get(Organization, org_id)
        if org is None or org.deleted_at is not None:
            raise NotFoundError("Organization not found")
        return org
