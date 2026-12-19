# AlumniConnect

**Students find alumni mentors who fit their skills and goals, book time with them, and keep a record of what they learned.**

[![CI](https://github.com/sandeephgowda8618/AlumniConnect/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sandeephgowda8618/AlumniConnect/actions/workflows/ci.yml)
[![CodeQL](https://github.com/sandeephgowda8618/AlumniConnect/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/sandeephgowda8618/AlumniConnect/actions/workflows/codeql.yml)
[![Release](https://img.shields.io/github/v/release/sandeephgowda8618/AlumniConnect)](https://github.com/sandeephgowda8618/AlumniConnect/releases)

![Mentor search. Each mentor has a match score with the five factors behind it.](Docs/Demo_images/Student_Find_Mentors.png)

A full-stack database project built with FastAPI, Next.js, MySQL, Neo4j and Redis. It is a tested portfolio project, not a live service; see [current status](#current-status).

## The problem

Students usually find mentors through personal contacts, so help depends on who you already know. Mentors who do volunteer are easily overbooked, and the advice they give is rarely written down.

AlumniConnect matches people on what they share, protects each mentor's limit, and keeps the notes and next steps from every session.

## Key features

- **Explained matches:** mentors are ranked on skills, career goal, field, experience and reviews, and students see all five scores.
- **Safe booking:** row locks in MySQL stop two students taking the same time, or a mentor going over their limit, even when requests arrive together.
- **The whole mentorship:** request, acceptance, booking, session notes, skill feedback and review.
- **Reliable notifications:** events are saved in the same transaction as the change, then delivered by a separate worker.
- **Three roles:** students, mentors and administrators, with permissions checked by the API on every request.
- **Programme insight:** skill demand, mentor workload, a request-to-review funnel and an audit log.

## Screenshots

The people and sessions shown are fictional.

| Student dashboard | Booking a session |
|---|---|
| ![Student dashboard with the next session and suggested mentors](Docs/Demo_images/Student_Dashboard.png) | ![A mentor's open times and the student's bookings](Docs/Demo_images/Student_Sessions.png) |
| **Mentor dashboard** | **Session notes** |
| ![Mentor dashboard with new requests and sessions](Docs/Demo_images/Mentor_Dashboard.png) | ![Session notes and next steps recorded by a mentor](Docs/Demo_images/Mentor_Sessions.png) |
| **Administrator overview** | **Mentorship funnel** |
| ![Student demand for each skill against mentor supply](Docs/Demo_images/Admin_Overview.png) | ![How many requests become bookings, sessions and reviews](Docs/Demo_images/Admin_Funnel.png) |

<details>
<summary>More screens</summary>

| | |
|---|---|
| ![Landing page](Docs/Demo_images/Main_Dashboard.png) | ![Sign in](Docs/Demo_images/Sign_in_page.png) |
| ![Create an account](Docs/Demo_images/Create_account_page.png) | ![A student's requests](Docs/Demo_images/Student_requests.png) |
| ![Student profile and skills](Docs/Demo_images/Student_profile.png) | ![A mentor's incoming requests](Docs/Demo_images/Mentor_Requests.png) |
| ![Mentor availability](Docs/Demo_images/Mentor_Availability.png) | ![Mentor profile](Docs/Demo_images/Mentor_profile.png) |
| ![Mentor workload](Docs/Demo_images/Admin_Workload.png) | ![Audit log](Docs/Demo_images/Admin_Audit_Log.png) |

</details>

## Architecture

```mermaid
flowchart LR
    UI["Next.js<br/>web app"] -->|REST + JWT| API["FastAPI<br/>modular monolith"]
    API -->|transactions| MySQL[("MySQL<br/>source of truth")]
    API -->|cache, sign-in limits| Redis[("Redis")]
    API -->|find candidates| Neo4j[("Neo4j")]
    MySQL -->|outbox events| Worker["Background<br/>worker"]
    Worker -->|notifications| MySQL
    Worker -->|graph updates| Neo4j
    Worker -->|clear stale data| Redis
```

MySQL decides every outcome. Redis and Neo4j only speed up and enrich reads, can be rebuilt from MySQL, and can go offline without stopping bookings.

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic |
| Data | MySQL 8 (25 tables), Neo4j 5, Redis 7 |
| Testing | Pytest, Playwright, Vitest, k6 |
| Delivery | Docker Compose, GitHub Actions, Trivy, CodeQL, Release Please |

## Try it

You need Docker with Compose, and Python 3 for the last step.

```bash
git clone https://github.com/sandeephgowda8618/AlumniConnect.git
cd AlumniConnect
cp .env.example .env        # then set SECRET_KEY in .env to any long random text
docker compose up --build --detach --wait
python3 scripts/demo_activity.py   # optional, run once: adds sample activity
```

Open <http://localhost:3000> and choose a demo account on the home page. API documentation is at <http://localhost:8000/docs>.

| Demo role | Email | Try this |
|---|---|---|
| Student | `aarav.sharma@alumniconnect.edu` | Open a mentor's score, then send a request |
| Mentor | `rohit.verma@alumniconnect.edu` | Accept a request and add an open time |
| Administrator | `admin@alumniconnect.edu` | Compare skill demand with mentor supply |

Every demo account uses the password `Password123!`. These accounts are for local use only.

## Tests and GitHub Actions

Results from [the CI run for v1.1.0](https://github.com/sandeephgowda8618/AlumniConnect/actions/runs/50507286500) on `main`, 19 December 2026:

| Check | Result |
|---|---|
| Backend tests against real MySQL, Redis and Neo4j | 353 passed |
| Backend line coverage | 93% overall; at least 89% in each of 11 critical modules |
| Browser tests across the full stack | 21 passed |
| Frontend unit tests | 5 passed |

Pull requests also run linting, type checks, dependency audits, CodeQL, migration and API compatibility checks, container scans, and a backup-and-restore test. [The v1.1.0 release run](https://github.com/sandeephgowda8618/AlumniConnect/actions/runs/50507286403) repeated the test and container checks before publishing the images.

## Current status

AlumniConnect is **not yet production-ready**. Of 164 planned QA cases, 100 are verified by automated tests, 46 partly, 15 not yet and 3 are blocked. The [QA status](Docs/implementation/QA_STATUS.md) lists each one.

Still open:

- Some high-priority checks on administrator actions, private data in reports and mentor limits
- The scheduled load test and ZAP security scan have not yet run on GitHub
- Long-running load, cache and outbox backlog tests
- Session reminders, and a way to end a mentorship
- Deployment to a hosted environment

## Read more

- [Technical guide](Docs/Technical_Guide.md): database design, matching, local setup, tests and releases
- [Operations runbook](Docs/implementation/Operations_Runbook.md): deploy, roll back, back up and restore
- [Requirements traceability](Docs/implementation/REQUIREMENTS_TRACEABILITY.md) and [design decisions](Docs/implementation/OPEN_DECISIONS.md)
- [Original specifications](Docs/reference/)
