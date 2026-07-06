"""Product and price book endpoints (generic CRUD + price book entry sub-routes)."""

import uuid

from fastapi import status

from app.api.crud_factory import build_crud_router
from app.api.deps import DbSession, OrgAuth, require_permissions
from app.models.sales import PriceBook, Product
from app.schemas.common import MessageResponse
from app.schemas.sales import (
    PriceBookCreate,
    PriceBookEntryCreate,
    PriceBookEntryOut,
    PriceBookOut,
    PriceBookUpdate,
    ProductCreate,
    ProductOut,
    ProductUpdate,
)
from app.services.sales import SalesService

router = build_crud_router(
    prefix="/products",
    tags=["products"],
    model=Product,
    out_schema=ProductOut,
    create_schema=ProductCreate,
    update_schema=ProductUpdate,
    read_perm="products:read",
    write_perm="products:write",
    delete_perm="products:write",
    searchable_fields=("name", "sku", "category"),
    sortable_fields=("name", "sku", "unit_price", "created_at", "updated_at"),
    filter_fields=("category", "is_active"),
)

price_books_router = build_crud_router(
    prefix="/price-books",
    tags=["price-books"],
    model=PriceBook,
    out_schema=PriceBookOut,
    create_schema=PriceBookCreate,
    update_schema=PriceBookUpdate,
    read_perm="products:read",
    write_perm="products:write",
    delete_perm="products:write",
    searchable_fields=("name",),
    sortable_fields=("name", "created_at", "updated_at"),
    filter_fields=("is_default", "currency"),
)


@price_books_router.get(
    "/{book_id}/entries",
    response_model=list[PriceBookEntryOut],
    dependencies=[require_permissions("products:read")],
)
async def list_price_book_entries(
    book_id: uuid.UUID, ctx: OrgAuth, db: DbSession
) -> list[PriceBookEntryOut]:
    entries = await SalesService(db).list_price_book_entries(ctx.organization_id, book_id)
    return [PriceBookEntryOut.model_validate(e) for e in entries]


@price_books_router.post(
    "/{book_id}/entries",
    response_model=PriceBookEntryOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("products:write")],
)
async def add_price_book_entry(
    book_id: uuid.UUID, payload: PriceBookEntryCreate, ctx: OrgAuth, db: DbSession
) -> PriceBookEntryOut:
    entry = await SalesService(db).add_price_book_entry(
        ctx.organization_id, book_id, product_id=payload.product_id, unit_price=payload.unit_price
    )
    return PriceBookEntryOut.model_validate(entry)


@price_books_router.delete(
    "/{book_id}/entries/{entry_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("products:write")],
)
async def remove_price_book_entry(
    book_id: uuid.UUID, entry_id: uuid.UUID, ctx: OrgAuth, db: DbSession
) -> MessageResponse:
    await SalesService(db).remove_price_book_entry(ctx.organization_id, book_id, entry_id)
    return MessageResponse(message="Price book entry removed")
