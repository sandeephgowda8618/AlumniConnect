# AlumniConnect API QA Collection — Correction and Coverage Report

**Generated:** 27 November 2026
**Contract source:** local FastAPI `app.openapi()` snapshot (OpenAPI 3.1); the live `/openapi.json` endpoint could not be reached from this execution session.
**Authoritative expected behavior:** `Docs/reference/AlumniConnect_Professional_QA_Test_Scenarios.pdf`, `Docs/implementation/AlumniConnect_Three_Layer_Correction_Report.md`, and `Docs/implementation/AlumniConnect_QA_Traceability_Matrix.md`.

## Deliverable and evidence

- Bruno 4.4 OpenCollection folder: `/Users/sandeeph/Documents/DBMS_Alumin_connect/AlumniConnect/qa/bruno/AlumniConnect Professional QA`
- Original QA IDs mapped: **164 / 164**, preserving `SES-008A`.
- HTTP request files: **541** (includes endpoint inventory, direct health requests, 164 case probes, priority suite copies, and E2E steps).
- Individually selectable original case requests: **164**. Live independent execution was not available; cases requiring actor tokens, seeded data, or a specific lifecycle state need their documented setup.
- Requests with automated Bruno test assertions: **541 / 541** (547 assertion script blocks, including additional business assertions in workflows).
- E2E workflows: **7**; request counts: E2E-001: 25, E2E-002: 16, E2E-003: 13, E2E-004: 20, E2E-005: 21, E2E-006: 23, E2E-007: 27.
- Cases marked for companion verification: **83 / 164** (SQL, cache/graph, worker, browser, concurrency, load, or transaction evidence).
- YAML parse: **passed** for all generated YAML files.
- Request path/method comparison: **passed, 0 mismatches across the generated HTTP requests**, against the source OpenAPI snapshot.
- Bruno app: version 4.4.0 detected. The app showed an earlier empty import stub; GUI access to the native folder-open flow timed out, so visible loading of this final collection was not confirmed. The existing Sample API Collection remained visible and untouched.

## API ↔ backend/data ↔ frontend mapping corrections reflected

The existing three-layer report documents the source-code corrections. This generated suite reflects and adds the following QA mapping details:

| Concern | API contract | Backend/data evidence | Frontend/test mapping |
|---|---|---|---|
| Authentication | Public register/login; protected operations use bearer auth | `TokenResponse` returns `access_token`, `user_id`, and role; role scopes are enforced per endpoint | Separate student, mentor, and admin token variables; fixed contract inventory to assign mentor/admin tokens rather than defaulting every route to student |
| Mentor registration | Uses `alumni_department_id` and `current_company_id` | Registration schema and mentor profile rows | Matches the corrected frontend registration payload |
| Booking cancellation | `POST /api/v1/bookings/{bookingId}/cancel` | Booking service + booking/session state + notification outbox | Matches corrected frontend POST method |
| Notification read | POST read/read-all routes | `notification` and `notification_outbox` records | Body text uses `body`; read actions use POST |
| Session feedback | `POST /api/v1/reviews/feedback` | `session_feedback` and outbox event | Includes student feedback journey; mentor UI check is kept as browser companion case SES-008A/SES-010 |
| Analytics Q28 | Skill demand/supply schema | `skill`, `student_skill`, `mentor_skill` aggregation | Corrected skill keys are represented in the mapped analytics cases |
| Capacity/discovery | Mentor profile update + recommendation discovery | MySQL count is authoritative; profile updates invalidate recommendation cache | E2E-002/003 include warm/refresh discovery assertions and sequential acceptance checks |
| Outbox schema | No public endpoint exposes raw outbox state | Actual table is `notification_outbox` with `delivery_status`; inbox rows are in `notification` | Companion SQL was corrected to use the real schema names |

## Three-layer corrections already in the application

From the correction report: mentor participant feedback UI; Q28 skill field consistency; aligned status unions; booking idempotency conflict response; recommendation cache invalidation on mentor changes; serialized capacity acceptance and availability overlap checks; cancellation and feedback outbox events; zero-capacity analytics handling; isolated test DB settings. Source changes are not repeated here. The three-layer report identifies remaining policy decisions: capacity bounds/default, capacity reduction below active count, request expiry, reminder scheduling, and DDL/ORM parity.

## Important functional boundaries

- Each original ID has an executable mapped API probe with a Bruno status/body assertion and its documented auth variable. Case probes use schema-derived sample bodies where the route accepts JSON; these are not equivalent to every partition, precondition, data assertion, or UI action in the PDF.
- The P0/P1/P2 folders are copies of those case probes so Bruno Runner can select a priority tier.
- E2E-001 chains token and ID capture across the mentorship lifecycle. E2E-002/003 create synthetic users, fill capacity through request acceptance, prime/refresh discovery, and assert sequential active counts/eligibility. E2E-004–007 are independent lifecycle sequences. They do not cover every duplicate/idempotency boundary required in the source QA PDF.
- The Local environment uses `http://localhost:8000`; catalogue fixture IDs default to `1` and must be checked against the isolated local seed data before running mutation groups. Accounts created by E2E runs persist; no destructive cleanup endpoint is invented.
- Backend source tests previously reported 9 passing on the isolated test DB in the supplied correction report. That is separate evidence and was not rerun as part of generating this collection.

## Actual execution status and blockers

- `GET http://localhost:8000/health`: **not executed successfully**; connection refused (`curl` HTTP status `000`) during this session.
- Non-destructive API smoke: **blocked** by the unavailable local backend.
- Any E2E workflow: **not run**. No live PASS is claimed.
- Redis and Neo4j were unavailable in the generation process; the Python app import used its resilient in-memory fallback. Those fallbacks do not verify live cache/graph behavior.
- Database, browser UX, outbox-worker retry/replay, rollback injection, and synchronized concurrency/load cases require their linked companion verification and are not proven by sequential Bruno runs.
- SQL companion scripts target only `alumniconnect_test`. Review and select that DB before running any SQL.

## What is not fully automated by this collection

The 164-case inventory is fully represented, but exact multi-request setup/assertions for every case, deep negative-state invariants, direct MySQL/cache/graph/worker assertions, real browser interaction, concurrency, and performance percentiles remain companion work. E2E-004–007 currently exercise their core sequential lifecycle, not every listed duplicate/retry/cutoff variant. This limitation is explicit in each case description and `verification/case-execution-gaps.md`; no companion-dependent case should be recorded as passed on its Bruno probe alone.
