"""Unit tests for pure business logic (no DB)."""
from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from app.models.enums import LeadStatus, Priority
from app.models.sales import _compute_totals
from app.services.lead import LeadService


def test_compute_totals_with_discount_and_tax() -> None:
    items = [
        SimpleNamespace(quantity=Decimal(2), unit_price=Decimal(100), discount_percent=Decimal(10), tax_rate=Decimal(10)),
        SimpleNamespace(quantity=Decimal(1), unit_price=Decimal(50), discount_percent=Decimal(0), tax_rate=Decimal(0)),
    ]
    subtotal, discount, tax, grand = _compute_totals(items)
    assert subtotal == Decimal(250)
    assert discount == Decimal(20)
    assert tax == Decimal(18)
    assert grand == Decimal(248)


def test_lead_scoring_bounds_and_signals() -> None:
    svc = LeadService(session=None)  # type: ignore[arg-type]
    high = SimpleNamespace(
        email="a@b.com", phone="555", company_name="Corp", job_title="CTO",
        estimated_value=Decimal(20000), priority=Priority.URGENT, status=LeadStatus.QUALIFIED,
    )
    low = SimpleNamespace(
        email=None, phone=None, company_name=None, job_title=None,
        estimated_value=Decimal(0), priority=Priority.LOW, status=LeadStatus.NEW,
    )
    assert svc.score_lead(high) == 100
    assert svc.score_lead(low) == 0
    assert 0 <= svc.score_lead(high) <= 100
