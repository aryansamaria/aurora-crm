"""RBAC permission catalog and default system-role permission maps."""

from __future__ import annotations

from app.models.enums import SystemRole

# Canonical permission keys: "<resource>:<action>"
PERMISSIONS: dict[str, str] = {
    # org administration
    "org:manage": "Manage organization settings and branding",
    "members:manage": "Invite, remove, and manage members and roles",
    "roles:manage": "Create and edit roles and permissions",
    "audit:read": "View audit logs",
    "apikeys:manage": "Manage API keys",
    "webhooks:manage": "Manage webhooks",
    "workflows:manage": "Create and manage automation workflows",
    "webforms:manage": "Manage web capture forms",
    # crm core
    "leads:read": "View leads",
    "leads:write": "Create and edit leads",
    "leads:delete": "Delete leads",
    "contacts:read": "View contacts",
    "contacts:write": "Create and edit contacts",
    "contacts:delete": "Delete contacts",
    "companies:read": "View companies",
    "companies:write": "Create and edit companies",
    "companies:delete": "Delete companies",
    "opportunities:read": "View opportunities",
    "opportunities:write": "Create and edit opportunities",
    "opportunities:delete": "Delete opportunities",
    "pipelines:manage": "Manage pipelines and stages",
    "activities:read": "View activities",
    "activities:write": "Create and edit activities",
    # sales
    "products:read": "View products",
    "products:write": "Manage products and price books",
    "quotes:read": "View quotes",
    "quotes:write": "Create and edit quotes",
    "orders:write": "Manage sales orders",
    "invoices:write": "Manage invoices",
    # analytics
    "reports:read": "View reports and dashboards",
    "data:export": "Export data",
    "data:import": "Import data",
}

ALL_PERMISSIONS = set(PERMISSIONS.keys())

_READ = {
    "leads:read",
    "contacts:read",
    "companies:read",
    "opportunities:read",
    "activities:read",
    "products:read",
    "quotes:read",
    "reports:read",
}
_WRITE = _READ | {
    "leads:write",
    "contacts:write",
    "companies:write",
    "opportunities:write",
    "activities:write",
    "quotes:write",
    "orders:write",
    "invoices:write",
    "data:export",
    "data:import",
}
_MANAGER = _WRITE | {
    "leads:delete",
    "contacts:delete",
    "companies:delete",
    "opportunities:delete",
    "pipelines:manage",
    "products:write",
    "workflows:manage",
    "webforms:manage",
}

ROLE_PERMISSIONS: dict[SystemRole, set[str]] = {
    SystemRole.OWNER: ALL_PERMISSIONS,
    SystemRole.ADMIN: ALL_PERMISSIONS - {"org:manage"},
    SystemRole.MANAGER: _MANAGER | {"members:manage", "audit:read", "reports:read"},
    SystemRole.MEMBER: _WRITE,
    SystemRole.VIEWER: _READ,
}

ROLE_DESCRIPTIONS: dict[SystemRole, str] = {
    SystemRole.OWNER: "Full control including billing and organization deletion",
    SystemRole.ADMIN: "Administrative access to all data and settings",
    SystemRole.MANAGER: "Manage team data, pipelines, and reports",
    SystemRole.MEMBER: "Create and edit CRM records",
    SystemRole.VIEWER: "Read-only access to CRM data",
}
