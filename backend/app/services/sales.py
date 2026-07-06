"""Sales business logic: document numbering, quotes/orders/invoices, conversions."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.enums import InvoiceStatus, OrderStatus, QuoteStatus
from app.models.sales import (
    Invoice,
    InvoiceLineItem,
    OrderLineItem,
    PriceBook,
    PriceBookEntry,
    Product,
    Quote,
    QuoteLineItem,
    SalesOrder,
)


class SalesService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # --- document numbering ---------------------------------------------
    async def _next_number(self, org_id: uuid.UUID, model: type, prefix: str) -> str:
        """Per-org sequential document number, e.g. ``Q-000123``."""
        count = await self.session.scalar(
            select(func.count()).select_from(model).where(model.organization_id == org_id)
        )
        return f"{prefix}-{int(count or 0) + 1:06d}"

    # --- helpers ---------------------------------------------------------
    @staticmethod
    def _build_items(item_cls: type, org_id: uuid.UUID, items: list) -> list:
        built = []
        for idx, li in enumerate(items):
            data = li.model_dump()
            data.setdefault("position", idx)
            built.append(item_cls(organization_id=org_id, **data))
        return built

    # --- Quote -----------------------------------------------------------
    async def get_quote(self, org_id: uuid.UUID, quote_id: uuid.UUID) -> Quote:
        quote = await self.session.get(Quote, quote_id)
        if quote is None or quote.organization_id != org_id or quote.deleted_at is not None:
            raise NotFoundError("Quote not found")
        await quote.awaitable_attrs.items
        return quote

    async def create_quote(self, org_id: uuid.UUID, user_id: uuid.UUID, payload) -> Quote:
        data = payload.model_dump(exclude={"items"})
        if not data.get("owner_id"):
            data["owner_id"] = user_id
        quote = Quote(
            organization_id=org_id,
            created_by_id=user_id,
            number=await self._next_number(org_id, Quote, "Q"),
            status=QuoteStatus.DRAFT,
            **data,
        )
        quote.items = self._build_items(QuoteLineItem, org_id, payload.items)
        quote.recalculate()
        self.session.add(quote)
        await self.session.flush()
        await self.session.refresh(quote)
        return quote

    async def update_quote(self, quote: Quote, payload) -> Quote:
        data = payload.model_dump(exclude_unset=True, exclude={"items"})
        for key, value in data.items():
            setattr(quote, key, value)
        if payload.items is not None:
            quote.items = self._build_items(QuoteLineItem, quote.organization_id, payload.items)
        quote.recalculate()
        await self.session.flush()
        await self.session.refresh(quote)
        return quote

    async def send_quote(self, quote: Quote) -> Quote:
        quote.status = QuoteStatus.SENT
        await self.session.flush()
        return quote

    async def accept_quote(self, quote: Quote) -> Quote:
        quote.status = QuoteStatus.ACCEPTED
        await self.session.flush()
        return quote

    async def decline_quote(self, quote: Quote) -> Quote:
        quote.status = QuoteStatus.DECLINED
        await self.session.flush()
        return quote

    async def convert_quote_to_order(self, quote: Quote, user_id: uuid.UUID) -> SalesOrder:
        order = SalesOrder(
            organization_id=quote.organization_id,
            created_by_id=user_id,
            owner_id=quote.owner_id or user_id,
            number=await self._next_number(quote.organization_id, SalesOrder, "SO"),
            quote_id=quote.id,
            contact_id=quote.contact_id,
            company_id=quote.company_id,
            currency=quote.currency,
            order_date=date.today(),
            notes=quote.notes,
            status=OrderStatus.DRAFT,
        )
        order.items = [
            OrderLineItem(
                organization_id=quote.organization_id,
                product_id=li.product_id,
                description=li.description,
                quantity=li.quantity,
                unit_price=li.unit_price,
                discount_percent=li.discount_percent,
                tax_rate=li.tax_rate,
                position=li.position,
            )
            for li in quote.items
        ]
        order.recalculate()
        self.session.add(order)
        await self.session.flush()
        await self.session.refresh(order)
        return order

    # --- Sales order -----------------------------------------------------
    async def get_order(self, org_id: uuid.UUID, order_id: uuid.UUID) -> SalesOrder:
        order = await self.session.get(SalesOrder, order_id)
        if order is None or order.organization_id != org_id or order.deleted_at is not None:
            raise NotFoundError("Sales order not found")
        await order.awaitable_attrs.items
        return order

    async def create_order(self, org_id: uuid.UUID, user_id: uuid.UUID, payload) -> SalesOrder:
        data = payload.model_dump(exclude={"items"})
        if not data.get("owner_id"):
            data["owner_id"] = user_id
        order = SalesOrder(
            organization_id=org_id,
            created_by_id=user_id,
            number=await self._next_number(org_id, SalesOrder, "SO"),
            status=OrderStatus.DRAFT,
            **data,
        )
        order.items = self._build_items(OrderLineItem, org_id, payload.items)
        order.recalculate()
        self.session.add(order)
        await self.session.flush()
        await self.session.refresh(order)
        return order

    async def update_order(self, order: SalesOrder, payload) -> SalesOrder:
        data = payload.model_dump(exclude_unset=True, exclude={"items"})
        for key, value in data.items():
            setattr(order, key, value)
        if payload.items is not None:
            order.items = self._build_items(OrderLineItem, order.organization_id, payload.items)
        order.recalculate()
        await self.session.flush()
        await self.session.refresh(order)
        return order

    async def confirm_order(self, order: SalesOrder) -> SalesOrder:
        order.status = OrderStatus.CONFIRMED
        await self.session.flush()
        return order

    async def convert_order_to_invoice(self, order: SalesOrder, user_id: uuid.UUID) -> Invoice:
        invoice = Invoice(
            organization_id=order.organization_id,
            created_by_id=user_id,
            owner_id=order.owner_id or user_id,
            number=await self._next_number(order.organization_id, Invoice, "INV"),
            order_id=order.id,
            contact_id=order.contact_id,
            company_id=order.company_id,
            currency=order.currency,
            issue_date=date.today(),
            status=InvoiceStatus.DRAFT,
        )
        invoice.items = [
            InvoiceLineItem(
                organization_id=order.organization_id,
                product_id=li.product_id,
                description=li.description,
                quantity=li.quantity,
                unit_price=li.unit_price,
                discount_percent=li.discount_percent,
                tax_rate=li.tax_rate,
                position=li.position,
            )
            for li in order.items
        ]
        invoice.recalculate()
        self.session.add(invoice)
        await self.session.flush()
        await self.session.refresh(invoice)
        return invoice

    # --- Invoice ---------------------------------------------------------
    async def get_invoice(self, org_id: uuid.UUID, invoice_id: uuid.UUID) -> Invoice:
        invoice = await self.session.get(Invoice, invoice_id)
        if invoice is None or invoice.organization_id != org_id or invoice.deleted_at is not None:
            raise NotFoundError("Invoice not found")
        await invoice.awaitable_attrs.items
        return invoice

    async def create_invoice(self, org_id: uuid.UUID, user_id: uuid.UUID, payload) -> Invoice:
        data = payload.model_dump(exclude={"items"})
        if not data.get("owner_id"):
            data["owner_id"] = user_id
        invoice = Invoice(
            organization_id=org_id,
            created_by_id=user_id,
            number=await self._next_number(org_id, Invoice, "INV"),
            status=InvoiceStatus.DRAFT,
            **data,
        )
        invoice.items = self._build_items(InvoiceLineItem, org_id, payload.items)
        invoice.recalculate()
        self.session.add(invoice)
        await self.session.flush()
        await self.session.refresh(invoice)
        return invoice

    async def update_invoice(self, invoice: Invoice, payload) -> Invoice:
        data = payload.model_dump(exclude_unset=True, exclude={"items"})
        for key, value in data.items():
            setattr(invoice, key, value)
        if payload.items is not None:
            invoice.items = self._build_items(
                InvoiceLineItem, invoice.organization_id, payload.items
            )
        invoice.recalculate()
        await self.session.flush()
        await self.session.refresh(invoice)
        return invoice

    async def send_invoice(self, invoice: Invoice) -> Invoice:
        invoice.status = InvoiceStatus.SENT
        await self.session.flush()
        return invoice

    async def pay_invoice(self, invoice: Invoice, amount: Decimal) -> Invoice:
        if invoice.status == InvoiceStatus.VOID:
            raise ConflictError("Cannot record a payment against a voided invoice")
        invoice.amount_paid = (invoice.amount_paid or Decimal(0)) + amount
        if invoice.amount_paid >= (invoice.grand_total or Decimal(0)):
            invoice.status = InvoiceStatus.PAID
            invoice.paid_at = datetime.now(UTC)
        elif invoice.amount_paid > 0:
            invoice.status = InvoiceStatus.PARTIALLY_PAID
        await self.session.flush()
        await self.session.refresh(invoice)
        return invoice

    # --- Price book entries ---------------------------------------------
    async def _get_price_book(self, org_id: uuid.UUID, book_id: uuid.UUID) -> PriceBook:
        book = await self.session.get(PriceBook, book_id)
        if book is None or book.organization_id != org_id or book.deleted_at is not None:
            raise NotFoundError("Price book not found")
        return book

    async def list_price_book_entries(
        self, org_id: uuid.UUID, book_id: uuid.UUID
    ) -> list[PriceBookEntry]:
        await self._get_price_book(org_id, book_id)
        stmt = (
            select(PriceBookEntry)
            .where(
                PriceBookEntry.organization_id == org_id,
                PriceBookEntry.price_book_id == book_id,
                PriceBookEntry.deleted_at.is_(None),
            )
            .order_by(PriceBookEntry.created_at)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def add_price_book_entry(
        self, org_id: uuid.UUID, book_id: uuid.UUID, *, product_id: uuid.UUID, unit_price: Decimal
    ) -> PriceBookEntry:
        await self._get_price_book(org_id, book_id)
        product = await self.session.get(Product, product_id)
        if product is None or product.organization_id != org_id or product.deleted_at is not None:
            raise NotFoundError("Product not found")
        existing = await self.session.scalar(
            select(PriceBookEntry).where(
                PriceBookEntry.price_book_id == book_id,
                PriceBookEntry.product_id == product_id,
                PriceBookEntry.deleted_at.is_(None),
            )
        )
        if existing is not None:
            raise ConflictError("Product already present in this price book")
        entry = PriceBookEntry(
            organization_id=org_id,
            price_book_id=book_id,
            product_id=product_id,
            unit_price=unit_price,
        )
        self.session.add(entry)
        await self.session.flush()
        await self.session.refresh(entry)
        return entry

    async def remove_price_book_entry(
        self, org_id: uuid.UUID, book_id: uuid.UUID, entry_id: uuid.UUID
    ) -> None:
        entry = await self.session.get(PriceBookEntry, entry_id)
        if (
            entry is None
            or entry.organization_id != org_id
            or entry.price_book_id != book_id
            or entry.deleted_at is not None
        ):
            raise NotFoundError("Price book entry not found")
        entry.deleted_at = datetime.now(UTC)
        await self.session.flush()
