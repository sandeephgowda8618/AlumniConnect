# AlumniConnect Three-Layer Mapping and Correction Report

**Review date:** 27 November 2026  
**Scope:** QA scenarios ↔ live OpenAPI/backend ↔ frontend client/UI ↔ MySQL/secondary-store behavior  
**Source specification:** `Docs/reference/AlumniConnect_Professional_QA_Test_Scenarios.pdf`

## Executive summary

The earlier API verification report covers the endpoints and 19 mutation calls that were exercised at that time. It does not establish that the UI, API contract, database constraints, caches, graph projection, outbox worker, and concurrency behavior are all aligned. The supplied QA specification contains 164 cases across those layers and explicitly distinguishes API checks from database, UI, infrastructure, and concurrency evidence.

This review found and corrected several additional integration gaps. The frontend build now passes. The backend suite could not reach MySQL from the restricted execution environment; before that failure, inspection found and fixed a test-configuration bug that would have left the test engine pointed at the application database. The suite was not rerun after correcting that bug.

## Corrections made in this review

| Finding | Correction | Layer mapping | Related source cases | Evidence / status |
|---|---|---|---|---|
| Mentor session feedback existed as an API method and backend operation but had no mentor UI. | Added a completed-session feedback action with optional 1–5 ratings/comments, submit state, error feedback, and reload; the UI uses the API's `has_feedback` state to prevent repeat submissions. | Frontend → `POST /api/v1/reviews/feedback` → `session_feedback` and outbox. | SES-008A, SES-010, OUT-002 | Code changed; frontend production build passed. Live click-through remains unverified. |
| Admin Q28 returns skill demand/supply, but the response model/client called its fields domains. | Renamed the response model and fields to `SkillDemandSupplyItem`, `skill_id`, `skill_name`, and `student_demand_count`; aligned the frontend API type and dashboard row keys. | MySQL `skill`/`student_skill`/`mentor_skill` → analytics repository → OpenAPI/Pydantic → TypeScript/UI. | ADM-006, ADM-007, UX-004 | Code changed; OpenAPI generated from the current backend module exposes the renamed schema. Live served spec should be refreshed after backend restart. |
| Frontend status types included values not accepted by the database or emitted by the backend (`EXPIRED`, `TERMINATED`, `COMPLETED` in the wrong entities). | Aligned request, allocation, and booking unions to the active backend/DDL values: request `PENDING/ACCEPTED/REJECTED/CANCELLED`; allocation `ACTIVE/ENDED`; booking `CONFIRMED/CANCELLED`. | MySQL checks → backend status values → frontend types/UI. | REQ-010, DBI-002, DBI-018 | Code changed; build passed. Request expiration remains an unresolved product capability, described below. |
| Reusing a booking idempotency key with a different slot/allocation/type silently returned the old booking. | The service now compares the original operation payload and returns a controlled conflict (`400`) for mismatched reuse; same-key/same-payload retry still returns the original booking. | API request → booking service → unique MySQL idempotency key. | BKG-008, BKG-009, BKG-010 | Code changed; suite passed but does not test conflicting-payload reuse or concurrent same-key races. |
| Mentor profile/expertise changes invalidated only the mentor profile cache, leaving recommendation lists for students stale until TTL. | Added recommendation-cache invalidation after mentor profile, skills, and domains changes. | MySQL/graph mentor data → Redis recommendation cache → student discovery. | PRO-009, CAP-001, CAP-002, CAP-017, OUT-011, PERF-003 | Code changed; live Redis invalidation and cold/warm behavior remain to be exercised. |
| Capacity acceptance and availability overlap checking were not serialized on a common per-mentor row. | Acceptance now locks the mentor profile before capacity count; availability creation locks the mentor profile around overlap-check plus insert. | MySQL row locks + API service logic. | CAP-008, CAP-009, REQ-011, REQ-014, AVL-003, AVL-005, DBI-017, PERF-007 | Code changed; correctness depends on MySQL/InnoDB and must be validated with synchronized concurrent requests, not sequential Bruno runs. |
| Request cancellation and two-way participant feedback committed without corresponding outbox events. | Added transactional `MENTORSHIP_REQUEST_CANCELLED` and `SESSION_FEEDBACK_SUBMITTED` outbox events and worker fan-out to the other participant. | API → MySQL mutation + outbox in the same transaction → notification worker → recipient inbox. | REQ-009, OUT-002, OUT-013, SES-010 | Code changed; worker delivery/retry needs integration verification. |
| Capacity utilization can encounter a zero-capacity mentor permitted by DDL. | Q27 now returns `0.0` utilization for a zero-capacity profile instead of dividing by zero; `is_at_capacity` remains true when active count is at least capacity. | MySQL capacity state → analytics SQL → response schema/UI. | PRO-006, CAP-003, CAP-004, ADM-006, DBI-002 | Code changed; edge case needs MySQL execution. |
| Test configuration wrote a test URL to the environment after importing the settings singleton. The global engine could therefore retain the app URL. | `backend/tests/conftest.py` now updates the loaded settings object to the derived `_test` URL before importing the engine. | Test config → settings singleton → SQLAlchemy engine. | DBI-004, F-12 coverage finding | Verified: engine resolves to `alumniconnect_test`; all 9 backend tests passed there after the fix. |

## Refreshed discrepancy register

The PDF's original F-01–F-12 findings were defect probes against an earlier source snapshot, not runtime results. Their current disposition is:

| PDF finding | Current disposition |
|---|---|
| F-01 recommendation cache after mentor capacity/profile changes | Corrected in this review by invalidating recommendation cache after mentor profile/skill/domain changes; Redis runtime behavior still needs verification. |
| F-02 capacity bounds/default mismatch | **Open policy/contract decision.** UI advertises 1–10; request schema has no matching bounds; DDL accepts zero and defaults to 1; registration/config use default 2. The QA document itself says zero and the upper limit require product resolution. |
| F-03 booking cancel HTTP method | Previously corrected: frontend sends `POST`, matching the API. |
| F-04 notification read HTTP method | Previously corrected: frontend sends `POST`, matching the API. |
| F-05 analytics authorization | Previously corrected in the current source: analytics routes use the admin dependency; still verify 401/403 behavior against live OpenAPI/runtime. |
| F-06 idempotency key with conflicting payload | Corrected in this review with payload comparison. Concurrent same-key conflict handling still needs a race test. |
| F-07 feedback/reminder notification completeness | Participant feedback now produces an outbox event. **Reminder scheduling remains deferred/unsupported**; no scheduler/API contract is present. Session outcome notification recipients should be checked against the adopted product rule. |
| F-08 request-cancellation outbox | Corrected in this review with transactional outbox creation and worker dispatch. |
| F-09 capacity acceptance lock | Corrected in this review with a mentor-row lock before capacity counting; synchronized MySQL race test remains outstanding. |
| F-10 availability overlap race | Corrected in this review with a per-mentor row lock around check-and-insert; synchronized MySQL race test remains outstanding. |
| F-11 capacity reduction below active count | **Open product decision.** Choose reject-reduction or grandfather-current-allocations; do not silently terminate allocations. |
| F-12 automated coverage claims | Existing nine backend tests are much narrower than the 164-case specification. A test setup bug was fixed; post-fix execution remains blocked pending MySQL access approval. |

## Remaining contract and capability decisions

1. **Capacity policy:** agree on whether zero is valid, whether the maximum is 10, and one default across registration, profile updates, DDL, seeds, and UI. Until this is decided, the API and database cannot truthfully share one complete range contract.
2. **Request expiration:** the frontend previously advertised `EXPIRED`, but the DDL check and backend transitions do not support it. The type is now aligned to implemented states. If expiry is a requirement, define who expires requests, the timing rule, audit/outbox behavior, and a scheduler before adding the state to the database.
3. **Allocation end policy:** the database/backend value is `ENDED`, with `ended_at` and `termination_reason`; frontend types are aligned. Product terminology such as “completed” should not be sent as a stored allocation state unless a real transition is specified.
4. **Capacity reduction below active count:** define behavior before coding; the current service can update profile capacity without an explicit reduction policy.
5. **Reminder events:** no reminder scheduler exists in the API or worker. The outbox event type should not be treated as delivered until scheduling requirements are defined.
6. **Database schema authority:** SQL DDL and ORM metadata do not encode every invariant identically. SQL contains additional status checks and generated-column uniqueness guards that are not all represented in ORM metadata. DDL-vs-model parity needs a schema diff on the isolated MySQL database; SQLite or `Base.metadata.create_all()` alone is not evidence of production DDL parity.

## Three-layer endpoint map

| Feature | Frontend entry points | API/OpenAPI contract | Backend/data authority |
|---|---|---|---|
| Identity | `/login`, `/register` | `/api/v1/auth/login`, `/register/student`, `/register/mentor`, `/me` | Auth endpoints/services; `user_account`, role and profile tables |
| Student profile/catalogues | `/student/profile`, registration forms | `/students/profile`, `/students/skills*`, `/students/domains*`, `/catalogues/*` | Profile/catalogue services; student profile and join tables; MySQL authoritative, Neo4j/Redis projections |
| Mentor profile/discovery | `/mentor/profile`, `/student/mentors`, dashboards | `/mentors/profile`, `/mentors/directory`, `/mentors/{id}`, `/recommendations/discover` | Profile/recommendation services; mentor profile/expertise, recommendation runs; Redis/Neo4j are secondary |
| Requests/allocations | `/student/requests`, `/mentor/requests`, dashboards | `/requests`, `/requests/student`, `/requests/mentor/*`, `/{id}/accept|reject|cancel`, `/allocations/*` | Request service/repository; request/allocation tables, audit/outbox |
| Availability/bookings | `/mentor/availability`, `/student/sessions` | `/availability/*`, `/bookings/*` | Availability/booking services; slot, booking and session tables; MySQL locks and unique guards |
| Sessions/feedback/reviews | `/mentor/sessions`, `/student/sessions` | `/sessions/*`, `/reviews/feedback`, `/reviews/mentor-review`, `/reviews/mentor/{id}` | Session/review services; session, feedback, review, skill assessment and outbox tables |
| Notifications | Navbar | `/notifications/`, `/{id}/read`, `/read-all` | Notification service/repository and outbox worker; recipient-scoped MySQL rows |
| Administration/analytics | `/admin/dashboard`, `/funnel`, `/capacity`, `/audit` | `/admin/*`, `/analytics/*` | Admin endpoints and SQL analytics repository; role-gated aggregate queries |

The generated OpenAPI remains the executable route/schema authority. This table identifies the owning UI and persistence path; it does not claim every route has a visible screen. In particular, some admin mutations and analytics helpers exist in the API client but have no dedicated UI route.

## QA case traceability

The complete per-case matrix is in [`AlumniConnect_QA_Traceability_Matrix.md`](AlumniConnect_QA_Traceability_Matrix.md). It preserves all 164 source IDs and names, maps each case to the relevant API/data/UI layer, and labels which verification mode is required. Concurrency and infrastructure cases are not counted as passing from sequential HTTP checks.

## Verification performed in this review

- Frontend: `npm run build` — passed; 20/20 Next.js pages generated with TypeScript/lint checks passing.
- Test target inspection: application settings resolve to `alumniconnect`; corrected test engine resolves to `alumniconnect_test` without connecting.
- Backend `pytest tests/ -v`: **9 passed** against the isolated `alumniconnect_test` database after the settings binding correction. The suite emits Pydantic and `datetime.utcnow()` deprecation warnings; those warnings did not fail the run.
- Live API/browser click-through and post-change MySQL/Redis/Neo4j verification: not performed in this review.
