"""Integration tests for sales documents and analytics."""
from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_quote_totals_and_conversion(auth_client: AsyncClient) -> None:
    quote = (
        await auth_client.post(
            "/api/v1/quotes",
            json={
                "title": "Proposal",
                "items": [
                    {"description": "Widget", "quantity": 2, "unit_price": 100, "discount_percent": 10, "tax_rate": 10},
                    {"description": "Service", "quantity": 1, "unit_price": 50, "discount_percent": 0, "tax_rate": 0},
                ],
            },
        )
    ).json()
    # subtotal 250, discount 20, tax on (200-20)=18 -> grand 248
    assert float(quote["grand_total"]) == pytest.approx(248.0)

    await auth_client.post(f"/api/v1/quotes/{quote['id']}/send")
    accepted = (await auth_client.post(f"/api/v1/quotes/{quote['id']}/accept")).json()
    assert accepted["status"] == "accepted"

    order = (await auth_client.post(f"/api/v1/quotes/{quote['id']}/convert-to-order")).json()
    assert float(order["grand_total"]) == pytest.approx(248.0)


async def test_dashboard_kpis_shape(auth_client: AsyncClient) -> None:
    kpis = (await auth_client.get("/api/v1/dashboard/kpis")).json()
    for key in (
        "total_open_pipeline", "weighted_pipeline", "won_value_this_month",
        "new_leads_this_month", "open_opportunities", "win_rate", "avg_deal_size",
    ):
        assert key in kpis


async def test_reports_run_whitelist(auth_client: AsyncClient) -> None:
    ok = await auth_client.post(
        "/api/v1/reports/run",
        json={"entity": "lead", "group_by": "status", "metric": "count"},
    )
    assert ok.status_code == 200
    bad = await auth_client.post(
        "/api/v1/reports/run",
        json={"entity": "lead", "group_by": "hacker_column", "metric": "count"},
    )
    assert bad.status_code == 422


async def test_export_leads_csv(auth_client: AsyncClient) -> None:
    await auth_client.post("/api/v1/leads", json={"title": "Exportable"})
    res = await auth_client.get("/api/v1/data/export/leads", params={"format": "csv"})
    assert res.status_code == 200
    assert "title" in res.text.lower()


async def test_workflow_create_and_notification(auth_client: AsyncClient) -> None:
    wf = (
        await auth_client.post(
            "/api/v1/workflows",
            json={
                "name": "Notify",
                "entity_type": "lead",
                "trigger": "record_created",
                "conditions": [],
                "actions": [{"type": "create_notification", "config": {"title": "New lead"}}],
                "is_active": True,
            },
        )
    ).json()
    assert wf["name"] == "Notify"
    runs = await auth_client.get(f"/api/v1/workflows/{wf['id']}/runs")
    assert runs.status_code == 200
