# Aurora CRM

A modern, enterprise-grade CRM SaaS — multi-tenant, API-first, and built for
high-performing sales teams. Aurora recreates the workflows of leading CRM
platforms with an entirely original architecture: FastAPI + SQLAlchemy 2 on the
backend, Next.js 15 on the frontend, and a full Docker deployment.

<p align="center"><em>Pipeline that predicts · Automation on autopilot · Enterprise-grade security</em></p>

---

## ✨ Features

| Area | Capabilities |
|------|-------------|
| **Identity & Tenancy** | Signup, login, JWT with refresh-token rotation, email verification, password reset, magic links, **TOTP 2FA** with backup codes, multi-organization workspaces, workspace switching |
| **RBAC** | 5 system roles + custom roles, granular permission catalog (32 permissions), invitations, audit logs |
| **CRM Core** | Leads (scoring + conversion), Contacts, Companies, Opportunities, unlimited Pipelines & Stages, **drag-and-drop Kanban**, Activities (calls/meetings/emails/tasks), Notes, Tags, timelines |
| **Sales** | Products, Price Books, Quotes → Orders → Invoices with automatic totals (discount + tax), payment tracking |
| **Automation** | Trigger → Condition → Action workflow engine, scheduled jobs, webhooks with HMAC signing, web capture forms |
| **Analytics** | Executive dashboard, KPIs, revenue trend, pipeline funnel, forecast, top performers, activity heatmap, deal insights |
| **AI Assist** | Lead scoring, email drafting, note summarization, forecast prediction, next-best-action (heuristic, no external calls) |
| **Platform** | Global search, saved filters, CSV/Excel import & export, notifications, REST API with OpenAPI docs, rate limiting |

## 🏗️ Architecture

```
                       ┌─────────────┐
                       │    Nginx    │  :80  (reverse proxy)
                       └──────┬──────┘
              ┌───────────────┴────────────────┐
              ▼                                 ▼
     ┌─────────────────┐              ┌───────────────────┐
     │  Next.js 15 SPA │  :3000       │  FastAPI backend  │  :8000
     │  React 19 + RQ  │──── /api ───▶│  SQLAlchemy 2     │
     └─────────────────┘              └─────────┬─────────┘
                                                 │
                        ┌────────────────────────┼─────────────────┐
                        ▼                         ▼                 ▼
                 ┌────────────┐          ┌──────────────┐   ┌──────────────┐
                 │ PostgreSQL │          │    Redis     │   │Celery worker │
                 │    16      │          │ cache/broker │◀──│   + beat     │
                 └────────────┘          └──────────────┘   └──────────────┘
```

**Backend** uses a clean layered design: **repositories** (data access, tenant
isolation, soft-delete) → **services** (business logic) → **API routers**
(HTTP/validation), with dependency injection for auth context and RBAC guards.
A generic audited CRUD router factory keeps every entity consistent.

**Frontend** is a Next.js 15 App Router app with React Query for server state, a
hand-built design system (Tailwind + CVA) inspired by Linear/Attio, dark/light
themes, a ⌘K command palette, and drag-and-drop powered by dnd-kit.

## 🚀 Quick start (Docker)

```bash
cp .env.example .env          # then set SECRET_KEY (openssl rand -hex 32)
docker compose up --build
```

Then open:

| URL | What |
|-----|------|
| http://localhost | The app (via Nginx) |
| http://localhost:3000 | Frontend directly |
| http://localhost:8000/docs | Swagger / OpenAPI |
| http://localhost:8025 | Mailhog (captured emails) |

The backend automatically runs migrations and seeds a demo workspace on first
boot. **Sign in with:**

```
Email:    demo@auroracrm.io
Password: demo12345
```

## 🧑‍💻 Local development

### Backend

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# start infra (or use your own Postgres/Redis)
docker compose up -d db redis mailhog

alembic upgrade head
python -m app.cli seed
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1 npm run dev
```

### Background workers

```bash
cd backend
celery -A app.workers.celery_app.celery_app worker --loglevel=info
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

## 🧪 Tests & quality

```bash
# Backend (needs Postgres + Redis running)
cd backend
TESTING=true pytest            # unit + integration
ruff check app                 # lint

# Frontend
cd frontend
npm run typecheck
npm run build
```

CI (GitHub Actions) runs backend lint + migrations + tests, frontend typecheck +
build, and Docker image builds on every push and PR.

## 📚 Project structure

```
crm/
├── backend/
│   ├── app/
│   │   ├── core/          # config, db, security, redis, permissions, exceptions
│   │   ├── models/        # SQLAlchemy models (43 tables, 9 domains)
│   │   ├── schemas/       # Pydantic v2 DTOs
│   │   ├── repositories/  # generic + per-entity data access
│   │   ├── services/      # business logic (auth, CRM, sales, analytics, …)
│   │   ├── api/           # deps, CRUD factory, v1 routers & endpoints
│   │   └── workers/       # Celery app + tasks
│   ├── alembic/           # migrations
│   ├── tests/             # unit + integration
│   └── Dockerfile
├── frontend/
│   ├── src/app/           # App Router: (auth) + (app) route groups
│   ├── src/components/    # UI primitives, shell, feature components
│   ├── src/lib/           # API client, auth, types, utils
│   └── Dockerfile
├── nginx/
├── .github/workflows/
├── docker-compose.yml
└── docs/
```

## 📖 API

- Interactive docs: `/docs` (Swagger) and `/redoc`.
- OpenAPI schema: `/openapi.json` (129 endpoints).
- Conventions: cursor-free pagination (`?page=&page_size=`), sorting (`?sort=-created_at`),
  full-text search (`?q=`), filtering by entity fields, and a consistent error
  envelope `{ "error": { "code", "message", "details" } }`.
- Auth: `Authorization: Bearer <access_token>` + `X-Organization-Id: <uuid>` for
  the active workspace.

See **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)** for production deployment and
**[docs/PRODUCTION_CHECKLIST.md](docs/PRODUCTION_CHECKLIST.md)** before going live.

## 📝 License

Original work. All architecture, code, schema, and UI are written from scratch.
