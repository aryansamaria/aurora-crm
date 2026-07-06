"""Integration tests for authentication and multi-tenancy."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _signup(client: AsyncClient) -> tuple[str, dict]:
    email = f"auth+{uuid.uuid4().hex[:10]}@example.com"
    res = await client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "secret123", "full_name": "Ada", "organization_name": "Acme"},
    )
    assert res.status_code == 201, res.text
    return email, res.json()


async def test_signup_creates_org_and_owner_permissions(client: AsyncClient) -> None:
    email, tokens = await _signup(client)
    h = {"Authorization": f"Bearer {tokens['access_token']}"}
    session = (await client.get("/api/v1/auth/session", headers=h)).json()
    assert session["user"]["email"] == email
    assert len(session["organizations"]) == 1
    assert "org:manage" in session["permissions"]


async def test_login_and_refresh_rotation(client: AsyncClient) -> None:
    email, tokens = await _signup(client)
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": "secret123"})
    assert login.status_code == 200
    refresh = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh.status_code == 200
    assert refresh.json()["access_token"] != tokens["access_token"]


async def test_login_wrong_password_rejected(client: AsyncClient) -> None:
    email, _ = await _signup(client)
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": "nope"})
    assert res.status_code == 401


async def test_default_roles_seeded(auth_client: AsyncClient) -> None:
    roles = (await auth_client.get("/api/v1/roles")).json()
    names = {r["name"] for r in roles}
    assert names == {"owner", "admin", "manager", "member", "viewer"}


async def test_invitation_flow(auth_client: AsyncClient) -> None:
    roles = (await auth_client.get("/api/v1/roles")).json()
    member = next(r for r in roles if r["name"] == "member")
    res = await auth_client.post(
        "/api/v1/invitations", json={"email": "invitee@example.com", "role_id": member["id"]}
    )
    assert res.status_code == 201
    invites = (await auth_client.get("/api/v1/invitations")).json()
    assert any(i["email"] == "invitee@example.com" for i in invites)


async def test_unauthenticated_rejected(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/members")).status_code == 401


async def test_forgot_password_no_account_leak(client: AsyncClient) -> None:
    res = await client.post("/api/v1/auth/forgot-password", json={"email": "ghost@ghost.example.com"})
    assert res.status_code == 200
