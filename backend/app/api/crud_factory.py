"""Factory building consistent, audited CRUD routers over BaseRepository.

Each generated router provides list (paginated/filtered/sortable/searchable),
retrieve, create, update, soft-delete, and restore, with tenant scoping, owner
and creator injection, and audit logging applied uniformly.
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.database import Base
from app.core.exceptions import NotFoundError
from app.models.enums import AuditAction
from app.repositories.base import BaseRepository
from app.schemas.common import MessageResponse, Page, PaginationParams
from app.services.audit import AuditService


def _coerce(value: str) -> Any:
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    try:
        return uuid.UUID(value)
    except ValueError:
        pass
    return value


def build_crud_router(
    *,
    prefix: str,
    tags: list[str],
    model: type[Base],
    out_schema: type[BaseModel],
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    read_perm: str,
    write_perm: str,
    delete_perm: str,
    searchable_fields: tuple[str, ...] = (),
    sortable_fields: tuple[str, ...] = ("created_at",),
    filter_fields: tuple[str, ...] = (),
    entity_type: str | None = None,
    default_sort: str = "-created_at",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=tags)
    etype = entity_type or model.__tablename__

    class _Repo(BaseRepository):
        pass

    _Repo.model = model  # type: ignore[assignment]
    _Repo.searchable_fields = searchable_fields
    _Repo.sortable_fields = sortable_fields
    _Repo.default_sort = default_sort

    def _serialize(obj: Base) -> Any:
        return out_schema.model_validate(obj)

    @router.get("", response_model=Page[out_schema], dependencies=[require_permissions(read_perm)])
    async def list_items(
        request: Request,
        ctx: OrgAuth,
        db: DbSession,
        params: PaginationParams = Depends(),
        include_deleted: bool = Query(False),
    ) -> Any:
        repo = _Repo(db)
        filters: dict[str, Any] = {}
        for field in filter_fields:
            raw = request.query_params.get(field)
            if raw is not None:
                filters[field] = _coerce(raw)
        items, total = await repo.list(
            org_id=ctx.organization_id,
            page=params.page,
            page_size=params.page_size,
            sort=params.sort,
            search=params.search,
            filters=filters,
        )
        return Page.build([_serialize(i) for i in items], total, params.page, params.page_size)

    @router.get(
        "/{item_id}", response_model=out_schema, dependencies=[require_permissions(read_perm)]
    )
    async def get_item(item_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> Any:
        obj = await _Repo(db).get(item_id, org_id=ctx.organization_id)
        if obj is None:
            raise NotFoundError(f"{etype.title()} not found")
        return _serialize(obj)

    @router.post(
        "",
        response_model=out_schema,
        status_code=status.HTTP_201_CREATED,
        dependencies=[require_permissions(write_perm)],
    )
    async def create_item(payload: create_schema, ctx: OrgAuth, db: DbSession) -> Any:
        data = payload.model_dump(exclude_unset=True)
        data["organization_id"] = ctx.organization_id
        if hasattr(model, "created_by_id"):
            data.setdefault("created_by_id", ctx.user.id)
        if hasattr(model, "owner_id") and not data.get("owner_id"):
            data["owner_id"] = ctx.user.id
        obj = await _Repo(db).create(**data)
        await AuditService(db).record(
            action=AuditAction.CREATE,
            actor_id=ctx.user.id,
            actor_email=ctx.user.email,
            organization_id=ctx.organization_id,
            entity_type=etype,
            entity_id=obj.id,
            summary=f"Created {etype}",
        )
        return _serialize(obj)

    @router.patch(
        "/{item_id}", response_model=out_schema, dependencies=[require_permissions(write_perm)]
    )
    async def update_item(
        item_id: uuid.UUID, payload: update_schema, ctx: OrgAuth, db: DbSession
    ) -> Any:
        repo = _Repo(db)
        obj = await repo.get(item_id, org_id=ctx.organization_id)
        if obj is None:
            raise NotFoundError(f"{etype.title()} not found")
        changes = payload.model_dump(exclude_unset=True)
        for key, value in changes.items():
            setattr(obj, key, value)
        await db.flush()
        await db.refresh(obj)
        await AuditService(db).record(
            action=AuditAction.UPDATE,
            actor_id=ctx.user.id,
            actor_email=ctx.user.email,
            organization_id=ctx.organization_id,
            entity_type=etype,
            entity_id=obj.id,
            summary=f"Updated {etype}",
            changes={k: str(v) for k, v in changes.items()},
        )
        return _serialize(obj)

    @router.delete(
        "/{item_id}",
        response_model=MessageResponse,
        dependencies=[require_permissions(delete_perm)],
    )
    async def delete_item(item_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
        repo = _Repo(db)
        obj = await repo.get(item_id, org_id=ctx.organization_id)
        if obj is None:
            raise NotFoundError(f"{etype.title()} not found")
        await repo.soft_delete(obj)
        await AuditService(db).record(
            action=AuditAction.DELETE,
            actor_id=ctx.user.id,
            actor_email=ctx.user.email,
            organization_id=ctx.organization_id,
            entity_type=etype,
            entity_id=item_id,
            summary=f"Deleted {etype}",
        )
        return MessageResponse(message=f"{etype.title()} deleted")

    @router.post(
        "/{item_id}/restore",
        response_model=out_schema,
        dependencies=[require_permissions(write_perm)],
    )
    async def restore_item(item_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> Any:
        from sqlalchemy import select

        stmt = select(model).where(model.id == item_id)
        if hasattr(model, "organization_id"):
            stmt = stmt.where(model.organization_id == ctx.organization_id)
        obj = (await db.execute(stmt)).scalar_one_or_none()
        if obj is None:
            raise NotFoundError(f"{etype.title()} not found")
        obj = await _Repo(db).restore(obj)
        return _serialize(obj)

    return router
