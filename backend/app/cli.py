"""Command-line utilities: database seeding and permission catalog sync.

Usage:
    python -m app.cli seed [--if-empty]
    python -m app.cli sync-permissions
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PERMISSIONS
from app.core.security import hash_password
from app.models.crm import Company, Contact, Lead, Opportunity, Pipeline, Stage
from app.models.enums import LeadSource, LeadStatus, Priority
from app.models.identity import Permission, User
from app.services.organization import OrganizationService

DEMO_EMAIL = "demo@auroracrm.io"
DEMO_PASSWORD = "demo12345"


async def sync_permissions() -> None:
    async with AsyncSessionLocal() as db:
        existing = {p.key for p in (await db.execute(select(Permission))).scalars()}
        added = 0
        for key, desc in PERMISSIONS.items():
            if key not in existing:
                db.add(Permission(key=key, description=desc, category=key.split(":")[0]))
                added += 1
        await db.commit()
        print(f"Permission catalog synced ({added} added, {len(PERMISSIONS)} total).")


async def seed(if_empty: bool = False) -> None:
    await sync_permissions()
    async with AsyncSessionLocal() as db:
        user_count = await db.scalar(select(func.count()).select_from(User))
        if if_empty and user_count:
            print("Database already has users; skipping seed (--if-empty).")
            return

        existing = await db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if existing:
            print("Demo user already exists; skipping seed.")
            return

        user = User(
            email=DEMO_EMAIL,
            full_name="Demo Admin",
            hashed_password=hash_password(DEMO_PASSWORD),
            is_email_verified=True,
        )
        db.add(user)
        await db.flush()

        org_svc = OrganizationService(db)
        org = await org_svc.create_organization(name="Aurora Demo Co", owner=user)

        # sample companies + contacts
        companies = [
            Company(
                organization_id=org.id,
                name="Globex Corporation",
                industry="Manufacturing",
                city="Austin",
                country="USA",
                owner_id=user.id,
            ),
            Company(
                organization_id=org.id,
                name="Initech",
                industry="Software",
                city="San Francisco",
                country="USA",
                owner_id=user.id,
            ),
            Company(
                organization_id=org.id,
                name="Umbrella Inc",
                industry="Pharma",
                city="Raccoon City",
                country="USA",
                owner_id=user.id,
            ),
        ]
        db.add_all(companies)
        await db.flush()

        contacts = [
            Contact(
                organization_id=org.id,
                first_name="Jane",
                last_name="Doe",
                email="jane@globex.com",
                job_title="VP Sales",
                company_id=companies[0].id,
                owner_id=user.id,
            ),
            Contact(
                organization_id=org.id,
                first_name="Peter",
                last_name="Gibbons",
                email="peter@initech.com",
                job_title="Engineer",
                company_id=companies[1].id,
                owner_id=user.id,
            ),
            Contact(
                organization_id=org.id,
                first_name="Alice",
                last_name="Chen",
                email="alice@umbrella.com",
                job_title="Director",
                company_id=companies[2].id,
                owner_id=user.id,
            ),
        ]
        db.add_all(contacts)

        # sample leads
        sources = list(LeadSource)
        for i in range(8):
            db.add(
                Lead(
                    organization_id=org.id,
                    title=f"Inbound inquiry #{i + 1}",
                    first_name=f"Lead{i + 1}",
                    email=f"lead{i + 1}@prospect.io",
                    company_name=f"Prospect {i + 1} LLC",
                    status=list(LeadStatus)[i % 4],
                    source=sources[i % len(sources)],
                    priority=list(Priority)[i % 4],
                    estimated_value=Decimal((i + 1) * 5000),
                    score=(i * 11) % 100,
                    owner_id=user.id,
                )
            )

        # sample opportunities across the default pipeline stages
        pipeline = await db.scalar(
            select(Pipeline).where(
                Pipeline.organization_id == org.id, Pipeline.is_default.is_(True)
            )
        )
        stages = list(
            (
                await db.execute(
                    select(Stage).where(Stage.pipeline_id == pipeline.id).order_by(Stage.position)
                )
            ).scalars()
        )
        open_stages = [s for s in stages if not s.is_won and not s.is_lost]
        for i in range(6):
            stage = open_stages[i % len(open_stages)]
            db.add(
                Opportunity(
                    organization_id=org.id,
                    name=f"{companies[i % 3].name} — Enterprise Deal",
                    pipeline_id=pipeline.id,
                    stage_id=stage.id,
                    stage=stage,
                    probability=stage.probability,
                    amount=Decimal((i + 2) * 12000),
                    contact_id=contacts[i % 3].id,
                    company_id=companies[i % 3].id,
                    expected_close_date=date.today() + timedelta(days=15 + i * 5),
                    board_position=i,
                    owner_id=user.id,
                )
            )

        await db.commit()
        print("=" * 56)
        print("  Seed complete. Sign in with:")
        print(f"    Email:    {DEMO_EMAIL}")
        print(f"    Password: {DEMO_PASSWORD}")
        print("=" * 56)


def main() -> None:
    parser = argparse.ArgumentParser(description="Aurora CRM CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    seed_p = sub.add_parser("seed", help="Seed demo data")
    seed_p.add_argument("--if-empty", action="store_true", help="Only seed if no users exist")
    sub.add_parser("sync-permissions", help="Sync the permission catalog")

    args = parser.parse_args()
    if args.command == "seed":
        asyncio.run(seed(if_empty=args.if_empty))
    elif args.command == "sync-permissions":
        asyncio.run(sync_permissions())


if __name__ == "__main__":
    main()
