# Deployment Guide

This guide covers deploying Aurora CRM to a production environment using Docker
Compose. The same images work on any container platform (ECS, GKE, Fly.io,
Kubernetes) with the environment variables described below.

## 1. Prerequisites

- Docker & Docker Compose v2
- A domain name pointing at your host (for TLS)
- SMTP credentials for transactional email (verification, reset, invites)
- Managed PostgreSQL 16 and Redis 7 are recommended for production (instead of
  the bundled `db`/`redis` containers)

## 2. Configure environment

```bash
cp .env.example .env
```

Set at minimum:

```env
ENVIRONMENT=production
DEBUG=false
SECRET_KEY=<openssl rand -hex 32>        # REQUIRED — rotate secrets, never reuse the default
SERVER_HOST=https://api.yourdomain.com
FRONTEND_URL=https://app.yourdomain.com
CORS_ORIGINS=["https://app.yourdomain.com"]

POSTGRES_SERVER=<managed-db-host>
POSTGRES_PASSWORD=<strong-password>

REDIS_HOST=<managed-redis-host>
REDIS_PASSWORD=<redis-password>

SMTP_HOST=<smtp-host>
SMTP_PORT=587
SMTP_TLS=true
SMTP_USER=<smtp-user>
SMTP_PASSWORD=<smtp-password>
EMAILS_FROM_EMAIL=no-reply@yourdomain.com

NEXT_PUBLIC_API_URL=https://app.yourdomain.com/api/v1
```

## 3. Build & launch

```bash
docker compose up --build -d
```

The `backend` service runs `alembic upgrade head`, seeds the permission catalog
(idempotently) and demo data (only if the DB is empty), then starts Gunicorn
with Uvicorn workers. `worker` and `beat` run Celery for automation, webhooks,
and scheduled jobs.

Verify:

```bash
curl -fsS http://localhost:8000/api/v1/health/ready
# {"status":"ok","checks":{"database":true,"redis":true}}
```

## 4. Database migrations

Migrations run automatically on backend startup. To run manually:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend alembic revision --autogenerate -m "change"   # dev
```

## 5. TLS / HTTPS

The bundled `nginx` service terminates HTTP on port 80 and proxies `/api`, `/ws`,
`/docs`, and everything else to the frontend. For production TLS, either:

- Put a managed load balancer / CDN (Cloudflare, ALB) in front of Nginx, **or**
- Add a `certbot` companion and a TLS `server {}` block to `nginx/nginx.conf`.

## 6. Scaling

- **Backend** is stateless — scale horizontally by increasing replicas. Gunicorn
  worker count is set with `-w` in the Dockerfile `CMD`.
- **Celery workers** scale independently; run multiple `worker` replicas. Keep
  exactly **one** `beat` scheduler.
- **PostgreSQL** — use a managed instance with connection pooling (PgBouncer);
  tune `DB_POOL_SIZE` / `DB_MAX_OVERFLOW`.
- **Redis** — used for caching, Celery broker/result, and rate limiting.

## 7. Backups & monitoring

- Schedule automated `pg_dump` backups (or use your managed provider's PITR).
- Health endpoints: `/api/v1/health` (liveness) and `/api/v1/health/ready`
  (readiness — checks DB + Redis). Docker `HEALTHCHECK` is configured.
- Logs are structured JSON in production (`structlog`); ship to your aggregator.

## 8. Zero-downtime updates

```bash
git pull
docker compose build backend frontend
docker compose up -d --no-deps backend frontend worker beat
```

Migrations are backward-compatible within a release; deploy the backend first.
