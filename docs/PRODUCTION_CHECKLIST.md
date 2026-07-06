# Production Readiness Checklist

## Security
- [ ] `SECRET_KEY` set to a unique value (`openssl rand -hex 32`) — never the default
- [ ] `ENVIRONMENT=production` and `DEBUG=false`
- [ ] `CORS_ORIGINS` restricted to your real frontend origin(s)
- [ ] TLS terminated in front of Nginx; HTTP redirects to HTTPS
- [ ] Database and Redis reachable only from the app network (no public ports)
- [ ] Redis password set (`REDIS_PASSWORD`)
- [ ] SMTP over TLS with real credentials
- [ ] Rate limits reviewed (`RATE_LIMIT_DEFAULT`, `RATE_LIMIT_AUTH`)
- [ ] 2FA encouraged for admin/owner accounts
- [ ] Audit logging verified (`/api/v1/audit-logs`)

## Data
- [ ] Managed PostgreSQL 16 with automated backups / PITR
- [ ] `alembic upgrade head` applied; migration history committed
- [ ] Connection pool sized for expected concurrency (`DB_POOL_SIZE`)
- [ ] Demo seed **not** run against production data (`seed --if-empty` guards this)

## Reliability
- [ ] Health checks wired into orchestrator (`/api/v1/health/ready`)
- [ ] ≥2 backend replicas behind the proxy
- [ ] ≥1 Celery `worker`, exactly **1** `beat`
- [ ] Structured logs shipped to an aggregator
- [ ] Error tracking (e.g. Sentry) configured
- [ ] Uptime/latency alerting (target: sub-300ms common API responses)

## Performance
- [ ] Redis caching operational (dashboard aggregates cached)
- [ ] DB indexes present (shipped in the schema; verify query plans under load)
- [ ] Gzip enabled at Nginx (configured)
- [ ] Frontend served as standalone Next.js build (configured)

## Operations
- [ ] CI green (lint, tests, typecheck, image builds)
- [ ] Rollback plan documented (previous image tags retained)
- [ ] Runbook for common incidents (DB failover, worker backlog)
- [ ] Secrets stored in a manager (not committed `.env`)
- [ ] Webhook endpoints validate the `X-Aurora-Signature` HMAC
