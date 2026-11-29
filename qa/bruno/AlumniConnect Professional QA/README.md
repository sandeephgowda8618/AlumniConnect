# AlumniConnect - Professional QA Test Suite

This is a Bruno 4.x OpenCollection for the AlumniConnect API. Generated request contracts come from the current FastAPI `app.openapi()` source snapshot. The live API was unavailable during generation, so no live smoke or E2E pass is claimed.

## Open in Bruno Desktop

1. In Bruno choose **Open Collection** and select this collection folder.
2. Select the **Local** environment. It points to `http://localhost:8000`.
3. Start the backend and ensure it targets the isolated `alumniconnect_test` database before running mutation cases.
4. Confirm `departmentId`, `companyId`, `skillId`, and `domainId` refer to actual local catalogue rows. Set `testPassword` to a local-only test password before running registrations; tokens start blank and are captured for workflow actors. For standalone protected cases, set the needed local actor token. Do not commit local credentials.
5. Run health requests first. A case folder contains the case request; select that folder in the Runner for its individual API probe.

## Coverage and execution semantics

- `00` contains non-destructive health and the exact OpenAPI route/method inventory.
- `01`–`10` contain each of the 164 original case IDs in its own folder, with an actual mapped route, method, authentication variable, a schema-derived body where applicable, and a Bruno assertion.
- `90` contains seven named E2E workflows. E2E-001 chains the complete mentorship lifecycle; E2E-002/003 create fresh actors and requests for capacity increase/decrease; E2E-004 through E2E-007 independently run booking, cancellation, session/review, or notification journeys.
- The capacity workflows assert sequential discovery eligibility and active-allocation counts; they do not certify synchronized race safety.
- `95`–`97` contain runnable copies of the matching P0, P1, and P2 case requests.
- `verification/` contains SQL companion checks and guidance for tests that cannot be proven by a sequential HTTP call.

## Important limits

The case folder requests are API probes mapped to the original cases; they do not encode every detailed boundary partition, setup operation, cleanup action, database assertion, browser assertion, or concurrency schedule described in the PDF. Schema-derived sample bodies can need valid seeded foreign keys and case-specific state. Cases labelled manual, infrastructure, worker, concurrency, or performance require the companion procedure and must not be marked complete from the API assertion alone. E2E-002/003 create their own synthetic actors and controlled allocation counts. Reminder scheduling is unsupported by current implementation. Capacity defaults/range and capacity reduction policy remain open product decisions.

## Authentication and chaining

Student, mentor and administrator credentials are represented by separate Local variables. E2E-001 registers and logs in distinct student and mentor actors; tokens are stored as `studentToken` and `mentorToken` and never overwrite each other. Bruno runtime variables use `bru.setVar()` and remain available to the ordered collection-run sequence. The primary workflow assumes Local seeded catalogue IDs and an admin token only for administrator-specific cases.

## Test data and cleanup

Run IDs are timestamped, and new accounts use `example.test` addresses. Mutations persist in MySQL; no destructive cleanup request is generated because the API has no safe test-data purge route. Use only the isolated `alumniconnect_test` database. Clean synthetic rows using the companion SQL guide after reviewing FK and audit/outbox dependencies.

## Assertions and failures

Every generated request includes an HTTP result assertion. Positive probes expect the OpenAPI success status; negative probes expect a 4xx. These are request-level checks, not proof of all semantic requirements. Inspect the response body, Bruno test results, API logs and the linked SQL/secondary-store procedure. An unmet chained field throws and halts dependent workflow execution.

## Run groups in Bruno Desktop

- Individual: open the case folder and run its request.
- Module: run the corresponding numbered module folder.
- P0/P1/P2: select `95`, `96`, or `97` and run that priority folder.
- End-to-end: select one folder under `90` and run it sequentially; E2E-001 is the full lifecycle and E2E-004–007 run the independent booking, cancel, session/review, and notification sequences.
- Full regression: run module folders in numeric order, then companion non-HTTP verification. There is no safe one-click full suite until database fixtures and cleanup are supplied.

## Source traceability

The 164 IDs and titles match `Docs/implementation/AlumniConnect_QA_Traceability_Matrix.md`, including `SES-008A`. See the generated `traceability.csv` for each mapped endpoint and whether companion verification is required.
