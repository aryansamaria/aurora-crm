"""Web capture form endpoints: authenticated CRUD plus a public submit route."""

import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy import func, select

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import NotFoundError
from app.models.automation import WebForm, WebFormSubmission
from app.models.crm import Lead
from app.models.enums import LeadSource, WebhookEvent
from app.schemas.automation import (
    WebFormCreate,
    WebFormOut,
    WebFormSubmitResult,
    WebFormUpdate,
)
from app.schemas.common import MessageResponse, Page, PaginationParams
from app.services.events import emit_event

router = APIRouter(prefix="/webforms", tags=["webforms"])


async def _get_webform(db: DbSession, org_id: uuid.UUID, webform_id: uuid.UUID) -> WebForm:
    stmt = select(WebForm).where(
        WebForm.id == webform_id,
        WebForm.organization_id == org_id,
        WebForm.deleted_at.is_(None),
    )
    form = (await db.execute(stmt)).scalar_one_or_none()
    if form is None:
        raise NotFoundError("Web form not found")
    return form


@router.get(
    "", response_model=Page[WebFormOut], dependencies=[require_permissions("webforms:manage")]
)
async def list_webforms(
    ctx: OrgAuth, db: DbSession, params: PaginationParams = Depends()
) -> Page[WebFormOut]:
    base = select(WebForm).where(
        WebForm.organization_id == ctx.organization_id, WebForm.deleted_at.is_(None)
    )
    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    stmt = (
        base.order_by(WebForm.created_at.desc())
        .offset((params.page - 1) * params.page_size)
        .limit(params.page_size)
    )
    items = [WebFormOut.model_validate(f) for f in (await db.execute(stmt)).scalars()]
    return Page.build(items, int(total), params.page, params.page_size)


@router.post(
    "",
    response_model=WebFormOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_permissions("webforms:manage")],
)
async def create_webform(payload: WebFormCreate, ctx: OrgAuth, db: DbSession) -> WebFormOut:
    form = WebForm(
        organization_id=ctx.organization_id,
        public_key=secrets.token_urlsafe(24)[:40],
        **payload.model_dump(),
    )
    db.add(form)
    await db.flush()
    await db.refresh(form)
    return WebFormOut.model_validate(form)


@router.get(
    "/{webform_id}",
    response_model=WebFormOut,
    dependencies=[require_permissions("webforms:manage")],
)
async def get_webform(webform_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> WebFormOut:
    return WebFormOut.model_validate(await _get_webform(db, ctx.organization_id, webform_id))


@router.patch(
    "/{webform_id}",
    response_model=WebFormOut,
    dependencies=[require_permissions("webforms:manage")],
)
async def update_webform(
    webform_id: uuid.UUID, payload: WebFormUpdate, ctx: OrgAuth, db: DbSession
) -> WebFormOut:
    form = await _get_webform(db, ctx.organization_id, webform_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(form, key, value)
    await db.flush()
    await db.refresh(form)
    return WebFormOut.model_validate(form)


@router.delete(
    "/{webform_id}",
    response_model=MessageResponse,
    dependencies=[require_permissions("webforms:manage")],
)
async def delete_webform(webform_id: uuid.UUID, ctx: OrgAuth, db: DbSession) -> MessageResponse:
    form = await _get_webform(db, ctx.organization_id, webform_id)
    form.deleted_at = datetime.now(UTC)
    await db.flush()
    return MessageResponse(message="Web form deleted")


def _lead_title(data: dict) -> str:
    name = " ".join(str(data[k]) for k in ("first_name", "last_name") if data.get(k)).strip()
    return (
        str(data.get("title") or "").strip()
        or name
        or str(data.get("email") or "").strip()
        or "Web form submission"
    )


@router.post(
    "/public/{public_key}/submit",
    response_model=WebFormSubmitResult,
    status_code=status.HTTP_201_CREATED,
)
async def submit_webform(
    public_key: str,
    request: Request,
    db: DbSession,
    data: dict[str, Any] = Body(default_factory=dict),
) -> WebFormSubmitResult:
    """Public, unauthenticated capture endpoint. Creates a submission and a lead."""
    stmt = select(WebForm).where(
        WebForm.public_key == public_key,
        WebForm.is_active.is_(True),
        WebForm.deleted_at.is_(None),
    )
    form = (await db.execute(stmt)).scalar_one_or_none()
    if form is None:
        raise NotFoundError("Web form not found")

    lead = Lead(
        organization_id=form.organization_id,
        owner_id=form.assign_owner_id,
        title=_lead_title(data),
        first_name=data.get("first_name"),
        last_name=data.get("last_name"),
        email=data.get("email"),
        phone=data.get("phone"),
        company_name=data.get("company_name") or data.get("company"),
        job_title=data.get("job_title"),
        source=LeadSource.WEB_FORM,
        description=data.get("message") or data.get("description"),
        custom_fields={
            k: v
            for k, v in data.items()
            if k
            not in {
                "first_name",
                "last_name",
                "email",
                "phone",
                "company_name",
                "company",
                "job_title",
                "title",
                "message",
                "description",
            }
        },
    )
    db.add(lead)
    await db.flush()

    submission = WebFormSubmission(
        organization_id=form.organization_id,
        web_form_id=form.id,
        data=data,
        lead_id=lead.id,
        ip_address=request.client.host if request.client else None,
    )
    db.add(submission)
    form.submission_count = (form.submission_count or 0) + 1
    await db.flush()

    await emit_event(db, form.organization_id, WebhookEvent.LEAD_CREATED, "lead", lead.id)

    return WebFormSubmitResult(
        submission_id=submission.id,
        lead_id=lead.id,
        redirect_url=form.redirect_url,
    )
