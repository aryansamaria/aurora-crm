"""Generic async repository implementing the repository pattern.

All CRM entities are tenant-scoped and soft-deletable. This base centralizes
tenant isolation, soft-delete filtering, pagination, sorting, and filtering so
concrete repositories only declare their model and any bespoke queries.
"""

from __future__ import annotations

import uuid
from datetime import UTC
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base, SoftDeleteMixin

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]
    # Columns eligible for the generic filter/sort/search interface.
    searchable_fields: tuple[str, ...] = ()
    sortable_fields: tuple[str, ...] = ("created_at",)
    default_sort: str = "-created_at"

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # --- query construction ---------------------------------------------
    @property
    def _is_soft_deletable(self) -> bool:
        return issubclass(self.model, SoftDeleteMixin)

    def _base_query(self, org_id: uuid.UUID | None = None) -> Select:
        stmt = select(self.model)
        if org_id is not None and hasattr(self.model, "organization_id"):
            stmt = stmt.where(self.model.organization_id == org_id)  # type: ignore[attr-defined]
        if self._is_soft_deletable:
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[attr-defined]
        return stmt

    def _apply_filters(self, stmt: Select, filters: dict[str, Any] | None) -> Select:
        if not filters:
            return stmt
        for field, value in filters.items():
            if value is None or not hasattr(self.model, field):
                continue
            column = getattr(self.model, field)
            if isinstance(value, list | tuple | set):
                stmt = stmt.where(column.in_(list(value)))
            else:
                stmt = stmt.where(column == value)
        return stmt

    def _apply_search(self, stmt: Select, term: str | None) -> Select:
        if not term or not self.searchable_fields:
            return stmt
        pattern = f"%{term.strip()}%"
        clauses = [
            getattr(self.model, f).ilike(pattern)
            for f in self.searchable_fields
            if hasattr(self.model, f)
        ]
        if clauses:
            from sqlalchemy import or_

            stmt = stmt.where(or_(*clauses))
        return stmt

    def _apply_sort(self, stmt: Select, sort: str | None) -> Select:
        sort = sort or self.default_sort
        descending = sort.startswith("-")
        field = sort.lstrip("-+")
        if field not in self.sortable_fields or not hasattr(self.model, field):
            field = self.default_sort.lstrip("-+")
            descending = self.default_sort.startswith("-")
        column = getattr(self.model, field)
        return stmt.order_by(column.desc() if descending else column.asc())

    # --- CRUD ------------------------------------------------------------
    async def get(self, id: uuid.UUID, org_id: uuid.UUID | None = None) -> ModelT | None:
        stmt = self._base_query(org_id).where(self.model.id == id)  # type: ignore[attr-defined]
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by(self, org_id: uuid.UUID | None = None, **kwargs: Any) -> ModelT | None:
        stmt = self._apply_filters(self._base_query(org_id), kwargs)
        result = await self.session.execute(stmt.limit(1))
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        org_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 25,
        sort: str | None = None,
        search: str | None = None,
        filters: dict[str, Any] | None = None,
        extra: list | None = None,
    ) -> tuple[list[ModelT], int]:
        stmt = self._base_query(org_id)
        stmt = self._apply_filters(stmt, filters)
        stmt = self._apply_search(stmt, search)
        if extra:
            stmt = stmt.where(*extra)

        count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = self._apply_sort(stmt, sort)
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        rows = (await self.session.execute(stmt)).scalars().all()
        return list(rows), int(total)

    async def create(self, **kwargs: Any) -> ModelT:
        obj = self.model(**kwargs)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    def add(self, obj: ModelT) -> ModelT:
        self.session.add(obj)
        return obj

    async def update(self, obj: ModelT, **kwargs: Any) -> ModelT:
        for key, value in kwargs.items():
            if value is not None or key in kwargs:
                setattr(obj, key, value)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def soft_delete(self, obj: ModelT) -> None:
        if self._is_soft_deletable:
            from datetime import datetime

            obj.deleted_at = datetime.now(UTC)  # type: ignore[attr-defined]
            await self.session.flush()
        else:
            await self.hard_delete(obj)

    async def restore(self, obj: ModelT) -> ModelT:
        if self._is_soft_deletable:
            obj.deleted_at = None  # type: ignore[attr-defined]
            await self.session.flush()
            await self.session.refresh(obj)
        return obj

    async def hard_delete(self, obj: ModelT) -> None:
        await self.session.delete(obj)
        await self.session.flush()

    async def count(self, org_id: uuid.UUID | None = None, **filters: Any) -> int:
        stmt = self._apply_filters(self._base_query(org_id), filters)
        count_stmt = select(func.count()).select_from(stmt.subquery())
        return int((await self.session.execute(count_stmt)).scalar_one())
