"""Integration tests for the CRM core: leads, pipeline, opportunities."""
from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_company_contact_link(auth_client: AsyncClient) -> None:
    comp = (await auth_client.post("/api/v1/companies", json={"name": "Globex"})).json()
    contact = (
        await auth_client.post(
            "/api/v1/contacts",
            json={"first_name": "Jane", "last_name": "Doe", "company_id": comp["id"]},
        )
    ).json()
    assert contact["full_name"] == "Jane Doe"
    listing = (await auth_client.get(f"/api/v1/companies/{comp['id']}/contacts")).json()
    assert listing["meta"]["total"] == 1


async def test_lead_score_and_convert(auth_client: AsyncClient) -> None:
    lead = (
        await auth_client.post(
            "/api/v1/leads",
            json={
                "title": "Big deal", "email": "bob@corp.io", "company_name": "Corp",
                "estimated_value": 50000, "priority": "high", "status": "qualified",
                "phone": "555", "job_title": "CTO",
            },
        )
    ).json()
    scored = (await auth_client.post(f"/api/v1/leads/{lead['id']}/score")).json()
    assert scored["score"] > 50
    result = (
        await auth_client.post(
            f"/api/v1/leads/{lead['id']}/convert",
            json={"create_opportunity": True, "create_company": True},
        )
    ).json()
    assert result["contact_id"] and result["opportunity_id"] and result["company_id"]


async def test_pipeline_kanban_and_move(auth_client: AsyncClient) -> None:
    pipelines = (await auth_client.get("/api/v1/pipelines")).json()
    pid = pipelines[0]["id"]
    stages = pipelines[0]["stages"]
    assert len(stages) == 6

    opp = (
        await auth_client.post(
            "/api/v1/opportunities",
            json={"name": "Deal A", "pipeline_id": pid, "stage_id": stages[0]["id"], "amount": 20000},
        )
    ).json()
    assert float(opp["expected_revenue"]) == pytest.approx(20000 * stages[0]["probability"] / 100)

    board = (await auth_client.get(f"/api/v1/pipelines/{pid}/board")).json()
    assert len(board["columns"]) == 6

    moved = (
        await auth_client.post(
            f"/api/v1/opportunities/{opp['id']}/move",
            json={"stage_id": stages[1]["id"], "board_position": 0},
        )
    ).json()
    assert moved["probability"] == stages[1]["probability"]


async def test_opportunity_win_and_forecast(auth_client: AsyncClient) -> None:
    pipelines = (await auth_client.get("/api/v1/pipelines")).json()
    pid, stages = pipelines[0]["id"], pipelines[0]["stages"]
    opp = (
        await auth_client.post(
            "/api/v1/opportunities",
            json={"name": "Winner", "pipeline_id": pid, "stage_id": stages[0]["id"], "amount": 30000},
        )
    ).json()
    won = (await auth_client.post(f"/api/v1/opportunities/{opp['id']}/win", json={"win_reason": "value"})).json()
    assert won["status"] == "won" and won["probability"] == 100
    forecast = (await auth_client.get("/api/v1/opportunities/reports/forecast")).json()
    assert forecast["won_count"] >= 1


async def test_search_and_pagination(auth_client: AsyncClient) -> None:
    await auth_client.post("/api/v1/companies", json={"name": "Findable Corp"})
    page = (await auth_client.get("/api/v1/companies", params={"q": "Findable", "page_size": 10})).json()
    assert page["meta"]["total"] >= 1
    assert page["items"][0]["name"] == "Findable Corp"
