# AlumniConnect — CI/CD & Deployment Readiness Checklist

**Date**: 2026-11-03  
**Status**: Authoritative Release Checklist  
**Target Repository**: `https://github.com/sandeephgowda8618/AlumniConnect.git`

---

## 1. Automated Continuous Integration (GitHub Actions)

| Check | Where | Passes when |
| :--- | :--- | :--- |
| Conventional commits | `ci.yml` / commits | The PR title and every commit follow the format |
| Backend quality | `ci.yml` / backend-quality | Ruff, mypy, Bandit and pip-audit are clean |
| Backend tests | `ci.yml` / backend-tests | All tests pass; 70% coverage overall, 85% on each critical module |
| Migrations and API contract | `ci.yml` / contracts | Released migrations are unchanged, the previous version's database upgrades, and the API has no breaking change |
| Frontend quality | `ci.yml` / frontend-quality | ESLint, TypeScript, unit tests and `npm audit` are clean |
| Browser tests | `ci.yml` / browser-tests | Playwright passes against the real stack |
| Images | `docker-build.yml` / build-scan | Both build, with no fixable high or critical vulnerability |
| Running stack | `docker-build.yml` / smoke | Compose starts healthy, sign-in works through the frontend, and a backup restores identically |
| Load and ZAP | `scheduled-checks.yml` | Weekly or on request: the testing plan's response times hold, and ZAP finds nothing high-risk |

---

## 2. Pre-Release Deployment Staging Verification

Prior to cutting a production release tag and promoting containers to production orchestration:

- [x] **Relational Schema Migrations Tested**:
  * `python -m app.db.migrate` creates or upgrades the schema, views, procedures and triggers. `schema.sql` and the other SQL files are reference copies; `tests/test_migrations.py` proves they match.
- [x] **Deterministic Seeding Verified**:
  * `backend/scripts/seed_demo_data.py` completes idempotently across all 19 accounts, 27 slots, 12 sessions, and reviews.
- [x] **P0 Concurrency Row-Locking Enforced**:
  * `sp_create_booking` and `BookingService.create_booking` lock student profile, availability slot, and allocation.
  * Zero double bookings observed under simulated simultaneous requests.
- [x] **P0 Authorization & IDOR Elimination**:
  * Cross-tenant inspection on `GET /api/v1/sessions/{id}` blocked with HTTP 403 Forbidden.
  * Mentor inbox, request acceptance, and profile editing endpoints reject mismatched caller IDs.
- [x] **P1 2-Hour Advance Cancellation Guard**:
  * `sp_cancel_booking` rejects cancellations within 2 hours of session start time (`BR-T16`, `BR-T17`).
- [x] **CORS Headers on All Response Statuses**:
  * Global exception handlers guarantee `Access-Control-Allow-Origin` on 401, 403, 404, 422, and 500 error responses.
- [x] **Container Security & Credentials**:
  * Dockerfiles execute as non-root users (`appuser` with UID 1000 / `nextjs` with UID 1001).
  * `docker-compose.yml` utilizes non-root database credentials and environment variable overrides.
- [x] **Live Health Monitoring Endpoint**:
  * `GET /health/live` reports that the process runs. `GET /health/ready` checks MySQL and its schema revision, Redis, Neo4j and the outbox.
- [x] **Frontend Discovery Onboarding Flow**:
  * Mentor discovery setup banner is automatically suppressed if the student has any skills configured in the DB.
  * Target Career Goal dropdown maps directly to platform domain catalogues.

---

## 3. Production Rollout & Release Execution Commands

### Local Testing & Development Stack
```bash
# Bring up entire stack with live reload
docker-compose up -d

# Check health of services
curl http://localhost:8000/health
```

### Deployment, rollback and recovery
See [Operations_Runbook.md](Operations_Runbook.md).
