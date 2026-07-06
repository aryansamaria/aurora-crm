"""Aggregate all v1 API routers."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    activities,
    ai,
    audit,
    auth,
    companies,
    contacts,
    dashboard,
    data,
    health,
    invoices,
    leads,
    members,
    notes,
    notifications,
    opportunities,
    orders,
    organizations,
    pipelines,
    products,
    quotes,
    reports,
    search,
    tags,
    users,
    webforms,
    webhooks,
    workflows,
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

# Sales
api_router.include_router(products.router)
api_router.include_router(products.price_books_router)
api_router.include_router(quotes.router)
api_router.include_router(orders.router)
api_router.include_router(invoices.router)

# Analytics, reporting & AI
api_router.include_router(dashboard.router)
api_router.include_router(reports.router)
api_router.include_router(ai.router)

# Automation, integrations & notifications
api_router.include_router(workflows.router)
api_router.include_router(webhooks.router)
api_router.include_router(notifications.router)
api_router.include_router(webforms.router)
api_router.include_router(search.router)
api_router.include_router(data.router)
