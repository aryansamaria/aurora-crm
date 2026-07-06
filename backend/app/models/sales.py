"""Sales entities: products, price books, quotes, orders, invoices, line items."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import InvoiceStatus, OrderStatus, QuoteStatus
from app.models.mixins import OrgScopedMixin, OwnedMixin


class Product(Base, OrgScopedMixin):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("organization_id", "sku", name="products_org_sku"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(80), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    cost: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), default="unit", nullable=False)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PriceBook(Base, OrgScopedMixin):
    __tablename__ = "price_books"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    entries: Mapped[list[PriceBookEntry]] = relationship(
        back_populates="price_book", cascade="all, delete-orphan"
    )


class PriceBookEntry(Base, OrgScopedMixin):
    __tablename__ = "price_book_entries"
    __table_args__ = (UniqueConstraint("price_book_id", "product_id", name="pbe_book_product"),)

    price_book_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("price_books.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    price_book: Mapped[PriceBook] = relationship(back_populates="entries")


class _LineItemBase:
    """Shared columns for quote/order/invoice line items."""

    product_id: Mapped[uuid.UUID | None]
    description: Mapped[str]
    quantity: Mapped[Decimal]
    unit_price: Mapped[Decimal]
    discount_percent: Mapped[Decimal]
    tax_rate: Mapped[Decimal]
    position: Mapped[int]


def _compute_totals(items: list) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Return (subtotal, discount_total, tax_total, grand_total)."""
    subtotal = Decimal(0)
    discount_total = Decimal(0)
    tax_total = Decimal(0)
    for it in items:
        line = (it.quantity or Decimal(0)) * (it.unit_price or Decimal(0))
        disc = line * (it.discount_percent or Decimal(0)) / Decimal(100)
        taxable = line - disc
        tax = taxable * (it.tax_rate or Decimal(0)) / Decimal(100)
        subtotal += line
        discount_total += disc
        tax_total += tax
    grand = subtotal - discount_total + tax_total
    return subtotal, discount_total, tax_total, grand


class Quote(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "quotes"

    number: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[QuoteStatus] = mapped_column(
        String(15), default=QuoteStatus.DRAFT, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    discount_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    tax_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    grand_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)

    items: Mapped[list[QuoteLineItem]] = relationship(
        back_populates="quote",
        cascade="all, delete-orphan",
        order_by="QuoteLineItem.position",
        lazy="selectin",
    )

    def recalculate(self) -> None:
        self.subtotal, self.discount_total, self.tax_total, self.grand_total = _compute_totals(
            self.items
        )


class QuoteLineItem(Base, OrgScopedMixin):
    __tablename__ = "quote_line_items"

    quote_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("quotes.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=1, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quote: Mapped[Quote] = relationship(back_populates="items")


class SalesOrder(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "sales_orders"

    number: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    quote_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("quotes.id", ondelete="SET NULL"), nullable=True
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[OrderStatus] = mapped_column(
        String(15), default=OrderStatus.DRAFT, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    order_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    discount_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    tax_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    grand_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)

    items: Mapped[list[OrderLineItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderLineItem.position",
        lazy="selectin",
    )

    def recalculate(self) -> None:
        self.subtotal, self.discount_total, self.tax_total, self.grand_total = _compute_totals(
            self.items
        )


class OrderLineItem(Base, OrgScopedMixin):
    __tablename__ = "order_line_items"

    order_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("sales_orders.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=1, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    order: Mapped[SalesOrder] = relationship(back_populates="items")


class Invoice(Base, OrgScopedMixin, OwnedMixin):
    __tablename__ = "invoices"

    number: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("sales_orders.id", ondelete="SET NULL"), nullable=True
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[InvoiceStatus] = mapped_column(
        String(20), default=InvoiceStatus.DRAFT, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    discount_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    tax_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    grand_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)

    items: Mapped[list[InvoiceLineItem]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="InvoiceLineItem.position",
        lazy="selectin",
    )

    def recalculate(self) -> None:
        self.subtotal, self.discount_total, self.tax_total, self.grand_total = _compute_totals(
            self.items
        )

    @property
    def balance_due(self) -> Decimal:
        return (self.grand_total or Decimal(0)) - (self.amount_paid or Decimal(0))


class InvoiceLineItem(Base, OrgScopedMixin):
    __tablename__ = "invoice_line_items"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=1, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invoice: Mapped[Invoice] = relationship(back_populates="items")
