# Operations runbook

MySQL is the only source of truth. Redis is a cache and Neo4j is a copy, so both can be lost and rebuilt. Commands run in `backend/`, or in the backend image, with the production settings.

## What works when something is down

| Down | Effect | `/health/ready` |
|---|---|---|
| MySQL, or its schema is at the wrong revision | Nothing works; the API refuses to start | 503 |
| Redis | Slower reads. The sign-in limit counts per server. | 200, `degraded` |
| Neo4j | Recommendations use each server's own copy of the graph. Updates wait in the outbox. | 200, `degraded` |
| Outbox worker | Bookings and requests work. Notifications and graph updates are late. | 200, `degraded` once events are overdue |

`/health/live` only says that the process is running. Use it for restarts and `/health/ready` for routing traffic.

## First production deployment

Set `ENVIRONMENT=production`, `DATABASE_URL`, `SECRET_KEY` (32 or more random characters), `CORS_ORIGINS`, `REDIS_*` and `NEO4J_*`. The API does not start with a missing, short or published key.

```bash
python -m app.db.migrate --seed-reference   # schema, roles and catalogues, no demo accounts
python -m app.db.create_admin --help        # production has no default administrator
python -m app.db.rebuild_projection
```

If the MySQL user lacks `SUPER`, the server needs `log_bin_trust_function_creators=1` to create the functions and triggers.

`DB_POOL_SIZE` (default 20) is the number of connections per API process and also the number of requests it handles at once; further requests wait. The total over all processes, plus the workers, must stay under MySQL's `max_connections`.

The published frontend image forwards `/api` to `http://backend:8000`. Give the API that name on the network, or rebuild the image with another `BACKEND_INTERNAL_URL`.

## Deploying a version

1. Take the image digests from `release.json` on the GitHub release and deploy by digest. `gh attestation verify oci://IMAGE@DIGEST --repo OWNER/REPO` proves where they were built.
2. Back up MySQL (below).
3. Run `python -m app.db.migrate` from the **new** image, once. It takes a lock, so a second run waits.
4. Replace the API and worker containers, then the frontend.
5. Check that `/health/ready` is `healthy` and shows the expected `build`.

A migration that finds conflicting data lists it and stops before changing anything. Correct the rows and run it again. MySQL cannot roll back schema changes, so a migration interrupted halfway is completed by running it again.

The API only runs at exactly its own schema revision. A release that contains a migration therefore needs a short maintenance window: stop the API and worker before step 3.

## Going back

- **The release had no migration:** deploy the previous digests.
- **The release had a migration:** fix forward with a new revision. Migrations have no downgrade, and the previous version refuses the newer schema.
- **The data is damaged:** stop the API and worker, restore the backup from step 2 into an empty database, deploy the previous digests and rebuild Neo4j. Changes made after the backup are lost.

## Backup and restore

```bash
mysqldump --single-transaction --routines --triggers alumniconnect > backup.sql
mysql -e "CREATE DATABASE alumniconnect_restored CHARACTER SET utf8mb4"
mysql alumniconnect_restored < backup.sql
python -m app.db.migrate --check            # with DATABASE_URL naming the restored database
python -m app.db.rebuild_projection
```

`scripts/restore-rehearsal.sh` does this against the running Compose stack and compares every table. CI runs it on each pull request. The time to restore production-sized data has not been measured.

## Neo4j or Redis lost or wrong

`python -m app.db.rebuild_projection` replaces the application's nodes in Neo4j with data from MySQL and clears cached recommendations. Redis needs nothing: it refills by itself.

## Late or failed events

`GET /api/v1/admin/outbox` shows the queue. An event is retried with growing delays, then marked `FAILED` with the reason in `notification_outbox.last_error`. After correcting the cause, `POST /api/v1/admin/outbox/retry-failed` queues the failed events again. Delivering an event twice does not create a second notification. Any number of workers can run.

## Finding an error

Users see only an error ID. Search the API log for it to find the stack trace.

## Adding a migration

1. Change `app/models/entities.py` and the reference SQL files, then add a revision in `app/db/migrations/versions/`. Never edit one that has been released; CI rejects it.
2. Make each step safe to run again, and check the existing data before changing anything, as `0002` does.
3. Run `pytest tests/test_migrations.py`.
