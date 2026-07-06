"""CSV / XLSX export and CSV import for core CRM entities."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crm import Company, Contact, Lead, Opportunity

# Supported entities -> (model, export columns, importable columns).
_ENTITIES: dict[str, dict[str, Any]] = {
    "leads": {
        "model": Lead,
        "export": (
            "id",
            "title",
            "first_name",
            "last_name",
            "email",
            "phone",
            "company_name",
            "job_title",
            "status",
            "source",
            "priority",
            "score",
            "estimated_value",
            "currency",
            "created_at",
        ),
        "import": (
            "title",
            "first_name",
            "last_name",
            "email",
            "phone",
            "company_name",
            "job_title",
            "status",
            "source",
            "priority",
            "estimated_value",
            "currency",
            "description",
        ),
        "required": ("title",),
        "decimal": ("estimated_value",),
    },
    "contacts": {
        "model": Contact,
        "export": (
            "id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "mobile",
            "job_title",
            "department",
            "created_at",
        ),
        "import": (
            "first_name",
            "last_name",
            "email",
            "phone",
            "mobile",
            "job_title",
            "department",
            "description",
        ),
        "required": ("first_name",),
        "decimal": (),
    },
    "companies": {
        "model": Company,
        "export": (
            "id",
            "name",
            "domain",
            "website",
            "industry",
            "size",
            "phone",
            "city",
            "state",
            "country",
            "annual_revenue",
            "created_at",
        ),
        "import": (
            "name",
            "domain",
            "website",
            "industry",
            "size",
            "phone",
            "city",
            "state",
            "country",
            "annual_revenue",
            "description",
        ),
        "required": ("name",),
        "decimal": ("annual_revenue",),
    },
    "opportunities": {
        "model": Opportunity,
        "export": (
            "id",
            "name",
            "amount",
            "currency",
            "probability",
            "status",
            "expected_close_date",
            "created_at",
        ),
        "import": ("name", "pipeline_id", "stage_id", "amount", "currency", "probability"),
        "required": ("name", "pipeline_id", "stage_id"),
        "decimal": ("amount",),
    },
}

SUPPORTED_ENTITIES = tuple(_ENTITIES.keys())

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CSV_MEDIA_TYPE = "text/csv"


def is_supported(entity: str) -> bool:
    return entity in _ENTITIES


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime | date):
        return value.isoformat()
    if hasattr(value, "value"):  # enum
        return str(value.value)
    return str(value)


async def fetch_rows(db: AsyncSession, org_id: uuid.UUID, entity: str) -> list[dict[str, Any]]:
    spec = _ENTITIES[entity]
    model = spec["model"]
    stmt = (
        select(model)
        .where(model.organization_id == org_id, model.deleted_at.is_(None))
        .order_by(model.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    columns = spec["export"]
    return [{col: getattr(obj, col, None) for col in columns} for obj in rows]


def export_columns(entity: str) -> tuple[str, ...]:
    return _ENTITIES[entity]["export"]


def build_csv(entity: str, rows: list[dict[str, Any]]) -> bytes:
    columns = export_columns(entity)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({col: _fmt(row.get(col)) for col in columns})
    return buf.getvalue().encode("utf-8")


def build_xlsx(entity: str, rows: list[dict[str, Any]]) -> bytes:
    from openpyxl import Workbook

    columns = export_columns(entity)
    wb = Workbook()
    ws = wb.active
    ws.title = entity[:31]
    ws.append(list(columns))
    for row in rows:
        ws.append([_fmt(row.get(col)) for col in columns])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_csv(content: bytes) -> list[dict[str, str]]:
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]


def _coerce_value(entity: str, column: str, raw: str) -> Any:
    value = raw.strip() if isinstance(raw, str) else raw
    if value in (None, ""):
        return None
    spec = _ENTITIES[entity]
    if column in spec["decimal"]:
        try:
            return Decimal(value)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"Invalid number for {column!r}: {raw!r}") from exc
    if column in ("pipeline_id", "stage_id"):
        try:
            return uuid.UUID(value)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid uuid for {column!r}: {raw!r}") from exc
    if column == "probability":
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError(f"Invalid integer for {column!r}: {raw!r}") from exc
    return value


async def import_rows(
    db: AsyncSession,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    entity: str,
    rows: list[dict[str, str]],
) -> dict[str, Any]:
    spec = _ENTITIES[entity]
    model = spec["model"]
    importable = set(spec["import"])
    required = spec["required"]

    created = 0
    errors: list[dict[str, Any]] = []
    for index, raw_row in enumerate(rows, start=1):
        try:
            data: dict[str, Any] = {}
            for column, raw in raw_row.items():
                if column in importable:
                    coerced = _coerce_value(entity, column, raw)
                    if coerced is not None:
                        data[column] = coerced
            missing = [c for c in required if not data.get(c)]
            if missing:
                raise ValueError(f"Missing required column(s): {', '.join(missing)}")
            obj = model(organization_id=org_id, **data)
            if hasattr(obj, "created_by_id"):
                obj.created_by_id = user_id
            if hasattr(obj, "owner_id") and getattr(obj, "owner_id", None) is None:
                obj.owner_id = user_id
            # Savepoint per row: a failing row rolls back only itself, leaving
            # previously imported rows intact for the final commit.
            async with db.begin_nested():
                db.add(obj)
                await db.flush()
            created += 1
        except Exception as exc:  # noqa: BLE001 - collect per-row failures
            errors.append({"row": index, "error": str(exc)})
    return {"created": created, "errors": errors}
