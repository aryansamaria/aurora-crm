"""Aggregate all v1 API routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    activities,
    audit,
    auth,
    companies,
    contacts,
    health,
    leads,
    members,
    notes,
    opportunities,
    organizations,
    pipelines,
    tags,
    users,
)

api_router = APIRouter()

# System & identity
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(organizations.router)
api_router.include_router(members.router)
api_router.include_router(audit.router)

# CRM core
api_router.include_router(companies.router)
api_router.include_router(contacts.router)
api_router.include_router(leads.router)
api_router.include_router(pipelines.router)
api_router.include_router(opportunities.router)
api_router.include_router(activities.router)
api_router.include_router(notes.router)
api_router.include_router(tags.router)
