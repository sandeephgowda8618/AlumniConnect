# Technical guide

The detail behind the [README](../README.md): database, matching, local setup, tests and releases.

- [Database](#database)
- [Matching](#matching)
- [Background worker](#background-worker)
- [Local setup](#local-setup)
- [Running automated tests](#running-automated-tests)
- [Checks and releases](#checks-and-releases)

## Database

MySQL is the only source of truth. Redis and Neo4j can be lost and rebuilt from it. The browser talks only to the API, never to a database.

### 25 Relational Tables
Located in `backend/app/db/schema.sql`:
1. `role` — System RBAC definitions (`ADMINISTRATOR`, `MENTOR`, `STUDENT`).
2. `department` — Academic departments.
3. `company` — Corporate organizations and employer affiliations.
4. `skill` — Normalized technical and soft skills catalogue.
5. `mentorship_domain` — Mentorship specializations and industry domains.
6. `user_account` — Core authentication identities, bcrypt password hashes, and statuses.
7. `student_profile` — 1-to-1 extension with roll numbers, academic batch, and career goals.
8. `mentor_profile` — 1-to-1 extension with job title, years experience, and mentee quotas.
9. `student_skill` — Student self-declared skills and proficiency rubrics.
10. `mentor_skill` — Mentor verified skills and endorsement metrics.
11. `student_domain_interest` — Student targeted learning interest tracks.
12. `mentor_domain_expertise` — Mentor primary and secondary specializations.
13. `mentorship_request` — Student-initiated mentorship proposals (`PENDING`, `ACCEPTED`, `REJECTED`).
14. `recommendation_run` — Audited recommendation executions.
15. `recommended_mentor` — Persisted scoring factors and rank positions.
16. `mentor_allocation` — Active 1-on-1 pairings resulting from accepted requests.
17. `mentor_availability` — Published booking time slots (`OPEN`, `BOOKED`, `BLOCKED`, `EXPIRED`).
18. `booking` — Reserved appointments with idempotency keys and cancellation histories.
19. `mentorship_session` — Offline mentorship meetings and mock interviews (`SCHEDULED`, `COMPLETED`, `NO_SHOW`).
20. `session_skill_assessment` — Mentor-recorded skill evaluations (`PROFICIENT`, `DEVELOPING`, `NEEDS_IMPROVEMENT`).
21. `session_feedback` — Two-way qualitative ratings and feedback.
22. `mentor_review` — Student 1–5 star reviews and published ratings.
23. `notification_outbox` — Transactional outbox event store for asynchronous fan-out.
24. `notification` — User in-app notifications and read statuses.
25. `audit_log` — Immutable security and administrative audit trail.

### Programs in the database

Located in `backend/app/db/procedures.sql`, `functions.sql`, `triggers.sql` and `views.sql`, and installed by the migrations.

- **Five stored procedures** for accepting a request, creating a booking, cancelling a booking, recording a session outcome and submitting a review. They show each workflow in SQL. The API performs the same workflows in its own Python transactions and does not call them.
- **One function**, `fn_rating_label`, which turns a rating into a word.
- **Seven triggers**. One writes request status changes to `audit_log`. Six refuse invalid changes to requests, allocations, bookings, sessions, reviews and feedback, including changes made outside the API.
- **Five views** for the mentor directory, ratings, student summaries, session outcomes and booking details.

The 32 queries of the SQL catalogue are in `backend/app/repositories/analytics_repository.py` and the other repositories.

### Keeping concurrent changes correct

Accepting a request, booking and cancelling lock the rows they depend on with `SELECT ... FOR UPDATE`, always in the same order, and check the rules again after taking the lock. `backend/tests/test_races.py` sends such requests at the same moment against real MySQL.

## Matching

Neo4j finds mentors who share skills, fields or a department with the student. MySQL then removes anyone who is full or not accepting requests, and the rest are scored:

$$\text{score} = 0.30 \cdot skills + 0.20 \cdot field + 0.20 \cdot goal + 0.15 \cdot experience + 0.15 \cdot reviews$$

Reviews use a Bayesian average, so one five-star review does not outrank twenty good ones. The weights are settings in `.env.example`. Scores are rule-based; no machine learning model is involved.

## Background worker

Each business change writes its event to `notification_outbox` in the same transaction. `backend/app/workers/outbox_worker.py` then delivers notifications, updates Neo4j and clears cached data. Events are delivered at least once, with retries and back-off, and duplicates are ignored.

## Local setup

### Prerequisites
- Python 3.12+
- Node.js 22+ and npm
- MySQL 8.0+ server running locally (or via Docker)
- (Optional for full containerization) Docker & Docker Compose

### Backend Setup
```bash
# Copy environment template and configure MySQL credentials in .env
cp .env.example backend/.env

# Navigate to backend directory
cd backend

# Install Python dependencies
pip install -r requirements.txt

# Ensure MySQL is running and the 'alumniconnect' database exists, then create or upgrade
# the schema and add the demo accounts. Existing databases keep their data.
python -m app.db.migrate --seed-demo

# Start FastAPI backend server. It refuses to start if the schema is not up to date.
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# In another terminal: the worker that sends notifications and updates Neo4j
python -m app.workers.outbox_worker
```
The FastAPI interactive Swagger documentation is available at: `http://localhost:8000/docs`

### Frontend Setup
```bash
# In a new terminal, navigate to frontend directory
cd frontend

# Install Node dependencies
npm ci

# Start Next.js development server
npm run dev
```
The Next.js web application is available at: `http://localhost:3000`

### Start everything with one command on a Mac

`scripts/dev.sh start`, `stop` and `status` run the stores, API, worker and frontend together. The script expects `backend/.env`, the Python environment in `backend/.venv`, a running Redis and Neo4j 5 in `~/.alumniconnect/neo4j`.

If MySQL has binary logging on, its administrator must enable `log_bin_trust_function_creators` before the migrations can create functions and triggers.

### Docker

The [README](../README.md#try-it) has the start command. MySQL, Redis and Neo4j are not published on host ports. A `migrate` container upgrades the schema, adds the demo accounts and rebuilds Neo4j before the API starts. `/health/live` says the API is running; `/health/ready` reports each dependency and fails only when MySQL or its schema is unusable.

Useful operations:

```bash
docker compose ps
docker compose logs -f backend frontend
docker compose stop
docker compose down
```

The named volumes preserve local database/cache/graph data. `docker compose down -v` permanently deletes those local volumes; use it only when you intentionally want a full local data reset.

## Running Automated Tests

The backend suite runs against real MySQL, Redis and Neo4j and drops and recreates its own database, `alumniconnect_test`. It refuses any other name in `TEST_DATABASE_URL`.

```bash
cd backend
python -m pytest -n 4 --dist loadgroup --cov=app --cov-report=json:reports/coverage.json
python scripts/check_coverage.py reports/coverage.json   # critical modules need 85%
python scripts/openapi_contract.py                       # after an intended API change
```

| File | Covers |
|---|---|
| `test_races.py` | Simultaneous requests: last mentee place, same or overlapping slots, double accept, cancel against accept |
| `test_booking_rules.py` | Booking, slot, request and session rules, and rollback when a late write fails |
| `test_api_security.py` | Every route's role, other people's records, forged and expired tokens, error contents |
| `test_outbox.py` | Claiming, retries, crashes, Neo4j outage and rebuild |
| `test_migrations.py` | Empty and older databases, conflicting data, parity with `schema.sql` |
| `test_configuration_and_health.py` | Startup checks, secrets, readiness, Redis outage |
| `test_qa_matrix.py` | Further cases from the QA matrix |

Browser tests start the API, the worker and the production frontend build themselves. Set `DATABASE_URL` to an empty database whose name ends in `_e2e`, and the `REDIS_*` and `NEO4J_*` settings:

```bash
cd frontend
npx playwright install chromium
BACKEND_INTERNAL_URL=http://127.0.0.1:8100 npm run build
npm run test:e2e
```

`python scripts/qa_status.py` in `backend/` then writes the state of every QA case to `Docs/implementation/QA_STATUS.md`. The load test is `k6 run performance/load.js`.

## Checks and releases

### Run checks locally

```bash
python -m pip install -r backend/requirements-dev.txt
cd backend
ruff check app tests scripts
ruff format --check app tests scripts
mypy app
bandit -r app -ll
pip-audit -r requirements.txt
```

Run the backend integration suite in containers:

```bash
cd ..
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit
```

The test Compose stack has no host-published database ports and runs against its own isolated services. Reports are written under `reports/backend/`. Remove test containers afterward with `docker compose -f docker-compose.test.yml down`; no test database volume is persisted.

Frontend checks and build:

```bash
cd frontend
npm ci
npm run lint
npx tsc --noEmit
npm audit --audit-level=high
npm run build
```

The frontend unit tests cover login request construction, saved authentication state, and expired-token cleanup. CI uploads JUnit results and runs these tests before the production build.

### Branches, checks, and releases

Work on feature branches and open pull requests to `main`. Configure a GitHub ruleset for `main` that requires the checks `CI passed` and `Start the stack, back up and restore`; committed files cannot enable it. The CodeQL and Dependabot configurations also need GitHub’s security features enabled for findings and update PRs to appear.

After conventional commits are merged to `main`, release-please opens or updates a release PR and changelog. Merging that PR creates the version tag and GitHub Release. The release workflow builds the images once, scans and smoke-tests them, checks that the tag is the commit it tested, and publishes those same images to GHCR under the version and the commit SHA. `release.json` on the release records the commit, image digests, migration revision, CI run and smoke test. No `latest` tag is published.

Deploying, rolling back, restoring and rebuilding Neo4j are described in [the operations runbook](implementation/Operations_Runbook.md).

Use Conventional Commit prefixes such as `feat:`, `fix:`, and `docs:` so release-please can select the appropriate semantic version increment. Review generated release notes and the version before merging the release PR; breaking changes need explicit review and must not be disguised as a patch.
