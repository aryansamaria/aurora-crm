"""Bulk data export (CSV/XLSX) and import (CSV) endpoints."""

from fastapi import APIRouter, File, Query, Response, UploadFile

from app.api.deps import DbSession, OrgAuth, require_permissions
from app.core.exceptions import ValidationError
from app.models.enums import AuditAction
from app.schemas.automation import ImportResult
from app.services import export_import
from app.services.audit import AuditService

router = APIRouter(prefix="/data", tags=["data"])


@router.get("/export/{entity}", dependencies=[require_permissions("data:export")])
async def export_entity(
    entity: str,
    ctx: OrgAuth,
    db: DbSession,
    format: str = Query("csv", pattern="^(csv|xlsx)$"),
) -> Response:
    if not export_import.is_supported(entity):
        raise ValidationError(
            f"Unsupported entity {entity!r}; expected one of "
            f"{', '.join(export_import.SUPPORTED_ENTITIES)}"
        )
    rows = await export_import.fetch_rows(db, ctx.organization_id, entity)

    if format == "xlsx":
        content = export_import.build_xlsx(entity, rows)
        media_type = export_import.XLSX_MEDIA_TYPE
        ext = "xlsx"
    else:
        content = export_import.build_csv(entity, rows)
        media_type = export_import.CSV_MEDIA_TYPE
        ext = "csv"

    await AuditService(db).record(
        action=AuditAction.EXPORT,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type=entity,
        entity_id=None,
        summary=f"Exported {len(rows)} {entity} as {ext}",
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{entity}.{ext}"'},
    )


@router.post(
    "/import/{entity}",
    response_model=ImportResult,
    dependencies=[require_permissions("data:import")],
)
async def import_entity(
    entity: str, ctx: OrgAuth, db: DbSession, file: UploadFile = File(...)
) -> ImportResult:
    if not export_import.is_supported(entity):
        raise ValidationError(
            f"Unsupported entity {entity!r}; expected one of "
            f"{', '.join(export_import.SUPPORTED_ENTITIES)}"
        )
    raw = await file.read()
    try:
        rows = export_import.parse_csv(raw)
    except Exception as exc:  # noqa: BLE001 - surface malformed uploads cleanly
        raise ValidationError(f"Could not parse CSV: {exc}") from exc

    result = await export_import.import_rows(db, ctx.organization_id, ctx.user.id, entity, rows)
    await AuditService(db).record(
        action=AuditAction.IMPORT,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email,
        organization_id=ctx.organization_id,
        entity_type=entity,
        entity_id=None,
        summary=f"Imported {result['created']} {entity} ({len(result['errors'])} errors)",
    )
    return ImportResult(**result)
