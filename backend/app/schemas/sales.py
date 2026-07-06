"""Sales schemas: products, price books, quotes, orders, invoices (+ line items)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import InvoiceStatus, OrderStatus, QuoteStatus
from app.schemas.common import TimestampedSchema


# --- Product -------------------------------------------------------------
class ProductBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    sku: str | None = Field(default=None, max_length=80)
    description: str | None = None
    unit_price: Decimal = Decimal(0)
    cost: Decimal = Decimal(0)
    currency: str = "USD"
    tax_rate: Decimal = Decimal(0)
    unit: str = "unit"
    category: str | None = Field(default=None, max_length=120)
    is_active: bool = True


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    sku: str | None = Field(default=None, max_length=80)
    description: str | None = None
    unit_price: Decimal | None = None
    cost: Decimal | None = None
    currency: str | None = None
    tax_rate: Decimal | None = None
    unit: str | None = None
    category: str | None = Field(default=None, max_length=120)
    is_active: bool | None = None


class ProductOut(TimestampedSchema, ProductBase):
    pass


# --- Price book ----------------------------------------------------------
class PriceBookBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    currency: str = "USD"
    is_default: bool = False


class PriceBookCreate(PriceBookBase):
    pass


class PriceBookUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    currency: str | None = None
    is_default: bool | None = None


class PriceBookOut(TimestampedSchema, PriceBookBase):
    pass


class PriceBookEntryCreate(BaseModel):
    product_id: uuid.UUID
    unit_price: Decimal = Decimal(0)


class PriceBookEntryOut(TimestampedSchema):
    price_book_id: uuid.UUID
    product_id: uuid.UUID
    unit_price: Decimal


# --- Line items (shared across quote/order/invoice) ----------------------
class LineItemIn(BaseModel):
    product_id: uuid.UUID | None = None
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Decimal(1)
    unit_price: Decimal = Decimal(0)
    discount_percent: Decimal = Field(default=Decimal(0), ge=0, le=100)
    tax_rate: Decimal = Field(default=Decimal(0), ge=0, le=100)
    position: int = 0


class LineItemOut(TimestampedSchema):
    product_id: uuid.UUID | None = None
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_percent: Decimal
    tax_rate: Decimal
    position: int


# --- Quote ---------------------------------------------------------------
class QuoteBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    opportunity_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    currency: str = "USD"
    valid_until: date | None = None
    notes: str | None = None
    owner_id: uuid.UUID | None = None


class QuoteCreate(QuoteBase):
    items: list[LineItemIn] = []


class QuoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    opportunity_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    currency: str | None = None
    valid_until: date | None = None
    notes: str | None = None
    owner_id: uuid.UUID | None = None
    items: list[LineItemIn] | None = None


class QuoteOut(TimestampedSchema, QuoteBase):
    number: str
    status: QuoteStatus
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    items: list[LineItemOut] = []


# --- Sales order ---------------------------------------------------------
class SalesOrderBase(BaseModel):
    quote_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    currency: str = "USD"
    order_date: date | None = None
    notes: str | None = None
    owner_id: uuid.UUID | None = None


class SalesOrderCreate(SalesOrderBase):
    items: list[LineItemIn] = []


class SalesOrderUpdate(BaseModel):
    quote_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    currency: str | None = None
    order_date: date | None = None
    notes: str | None = None
    owner_id: uuid.UUID | None = None
    items: list[LineItemIn] | None = None


class SalesOrderOut(TimestampedSchema, SalesOrderBase):
    number: str
    status: OrderStatus
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    items: list[LineItemOut] = []


# --- Invoice -------------------------------------------------------------
class InvoiceBase(BaseModel):
    order_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    currency: str = "USD"
    issue_date: date | None = None
    due_date: date | None = None
    notes: str | None = None
    owner_id: uuid.UUID | None = None


class InvoiceCreate(InvoiceBase):
    items: list[LineItemIn] = []


class InvoiceUpdate(BaseModel):
    order_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    currency: str | None = None
    issue_date: date | None = None
    due_date: date | None = None
    notes: str | None = None
    owner_id: uuid.UUID | None = None
    items: list[LineItemIn] | None = None


class InvoiceOut(TimestampedSchema, InvoiceBase):
    number: str
    status: InvoiceStatus
    amount_paid: Decimal
    paid_at: datetime | None = None
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    balance_due: Decimal
    items: list[LineItemOut] = []


class PayInvoiceRequest(BaseModel):
    amount: Decimal = Field(gt=0)
