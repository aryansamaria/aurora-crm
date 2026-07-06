"""Pytest fixtures: async httpx client over the ASGI app, and helpers."""
from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def auth_client(client: AsyncClient) -> AsyncGenerator[AsyncClient, None]:
    """A client signed up with a fresh org and authenticated headers set."""
    email = f"test+{uuid.uuid4().hex[:10]}@example.com"
    res = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "testpass123",
            "full_name": "Test User",
            "organization_name": "Test Org",
        },
    )
    assert res.status_code == 201, res.text
    tokens = res.json()
    client.headers["Authorization"] = f"Bearer {tokens['access_token']}"
    session = (await client.get("/api/v1/auth/session")).json()
    if session["active_organization_id"]:
        client.headers["X-Organization-Id"] = session["active_organization_id"]
    yield client
