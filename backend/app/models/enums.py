"""Enumerations used across the domain model (stored as SQL enums / strings)."""

from __future__ import annotations

import enum


class StrEnum(str, enum.Enum):
    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    INVITED = "invited"
    SUSPENDED = "suspended"


class SystemRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    MEMBER = "member"
    VIEWER = "viewer"


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"
    EXPIRED = "expired"


class AuditAction(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    LOGOUT = "logout"
    INVITE = "invite"
    EXPORT = "export"
    IMPORT = "import"
    LOGIN_FAILED = "login_failed"


class LeadStatus(StrEnum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    UNQUALIFIED = "unqualified"
    CONVERTED = "converted"


class LeadSource(StrEnum):
    WEBSITE = "website"
    REFERRAL = "referral"
    COLD_CALL = "cold_call"
    EMAIL_CAMPAIGN = "email_campaign"
    SOCIAL = "social"
    EVENT = "event"
    WEB_FORM = "web_form"
    IMPORT = "import"
    OTHER = "other"


class OpportunityStatus(StrEnum):
    OPEN = "open"
    WON = "won"
    LOST = "lost"


class ActivityType(StrEnum):
    CALL = "call"
    MEETING = "meeting"
    EMAIL = "email"
    TASK = "task"


class ActivityStatus(StrEnum):
    PLANNED = "planned"
    DONE = "done"
    CANCELLED = "cancelled"
    OVERDUE = "overdue"


class Priority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class QuoteStatus(StrEnum):
    DRAFT = "draft"
    SENT = "sent"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    EXPIRED = "expired"


class OrderStatus(StrEnum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"


class InvoiceStatus(StrEnum):
    DRAFT = "draft"
    SENT = "sent"
    PAID = "paid"
    PARTIALLY_PAID = "partially_paid"
    OVERDUE = "overdue"
    VOID = "void"


class WorkflowTrigger(StrEnum):
    RECORD_CREATED = "record_created"
    RECORD_UPDATED = "record_updated"
    STAGE_CHANGED = "stage_changed"
    FIELD_CHANGED = "field_changed"
    ACTIVITY_COMPLETED = "activity_completed"
    SCHEDULED = "scheduled"


class WorkflowActionType(StrEnum):
    SEND_EMAIL = "send_email"
    CREATE_NOTIFICATION = "create_notification"
    ASSIGN_USER = "assign_user"
    UPDATE_FIELD = "update_field"
    UPDATE_STAGE = "update_stage"
    CREATE_ACTIVITY = "create_activity"
    CALL_WEBHOOK = "call_webhook"
    ADD_TAG = "add_tag"
    DELAY = "delay"


class WorkflowRunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class EntityType(StrEnum):
    LEAD = "lead"
    CONTACT = "contact"
    COMPANY = "company"
    OPPORTUNITY = "opportunity"
    ACTIVITY = "activity"
    QUOTE = "quote"
    ORDER = "order"
    INVOICE = "invoice"
    PRODUCT = "product"


class NotificationType(StrEnum):
    MENTION = "mention"
    ASSIGNMENT = "assignment"
    ACTIVITY_DUE = "activity_due"
    DEAL_WON = "deal_won"
    DEAL_LOST = "deal_lost"
    WORKFLOW = "workflow"
    SYSTEM = "system"


class CustomFieldType(StrEnum):
    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    DATETIME = "datetime"
    BOOLEAN = "boolean"
    SELECT = "select"
    MULTI_SELECT = "multi_select"
    EMAIL = "email"
    URL = "url"
    CURRENCY = "currency"


class WebhookEvent(StrEnum):
    LEAD_CREATED = "lead.created"
    LEAD_UPDATED = "lead.updated"
    CONTACT_CREATED = "contact.created"
    OPPORTUNITY_CREATED = "opportunity.created"
    OPPORTUNITY_STAGE_CHANGED = "opportunity.stage_changed"
    OPPORTUNITY_WON = "opportunity.won"
    OPPORTUNITY_LOST = "opportunity.lost"
    ACTIVITY_CREATED = "activity.created"
