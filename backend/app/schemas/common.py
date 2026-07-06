"""Shared Pydantic schemas: pagination, query params, generic envelopes."""

import uuid
from datetime import datetime
from typing import Annotated, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict

from app.core.config import settings

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TimestampedSchema(ORMModel):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int
    has_next: bool
    has_prev: bool


class Page(BaseModel, Generic[T]):
    items: list[T]
    meta: PageMeta

    @classmethod
    def build(cls, items: list[T], total: int, page: int, page_size: int) -> "Page[T]":
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return cls(
            items=items,
            meta=PageMeta(
                page=page,
                page_size=page_size,
                total=total,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_prev=page > 1,
            ),
        )


class PaginationParams:
    """FastAPI dependency capturing common list query parameters."""

    def __init__(
        self,
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[
            int, Query(ge=1, le=settings.MAX_PAGE_SIZE)
        ] = settings.DEFAULT_PAGE_SIZE,
        sort: Annotated[str | None, Query(description="Field name; prefix with - for desc")] = None,
        q: Annotated[str | None, Query(description="Full-text search term")] = None,
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.sort = sort
        self.search = q


class MessageResponse(BaseModel):
    message: str
    success: bool = True


class IDResponse(BaseModel):
    id: uuid.UUID
