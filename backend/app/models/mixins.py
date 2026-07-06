"""Reusable ORM mixins for tenant scoping and ownership."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.core.database import SoftDeleteMixin, TimestampMixin, UUIDMixin


class OrgScopedMixin(UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Standard base for every tenant-owned entity.

    Provides UUID pk, audit timestamps, soft delete, and an indexed FK to the
    owning organization enforcing hard tenant isolation at the schema level.
    """

    @declared_attr
    def organization_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(
            PG_UUID(as_uuid=True),
            ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )


class OwnedMixin:
    """Adds a nullable owner (assigned user) and creator audit column."""

    @declared_attr
    def owner_id(cls) -> Mapped[uuid.UUID | None]:
        return mapped_column(
            PG_UUID(as_uuid=True),
            ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        )

    @declared_attr
    def created_by_id(cls) -> Mapped[uuid.UUID | None]:
        return mapped_column(
            PG_UUID(as_uuid=True),
            ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        )
