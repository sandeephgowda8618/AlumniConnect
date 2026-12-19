"""Startup checks, settings, readiness and behaviour while a dependency is down."""

import pytest
import redis
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core import health
from app.core.config import PUBLISHED_SECRETS, Settings, settings
from app.core.redis_client import redis_client
from app.db import init_db
from app.db.migrate import SchemaError
from app.main import app
from tests.conftest import MENTOR, STUDENT

GOOD_SECRET = "k" * 40
URL = "mysql+pymysql://u:hunter2@db/x"


def build(**values) -> Settings:
    return Settings(_env_file=None, DATABASE_URL=values.pop("DATABASE_URL", URL), **values)


@pytest.mark.parametrize("environment", ["production", "staging", "prodution"])
@pytest.mark.parametrize("secret", ["", "short", *sorted(PUBLISHED_SECRETS)])
def test_production_refuses_missing_weak_or_published_secrets(environment, secret):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        build(ENVIRONMENT=environment, SECRET_KEY=secret)


def test_production_accepts_a_private_secret_and_exact_origins():
    assert build(ENVIRONMENT="production", SECRET_KEY=GOOD_SECRET).SECRET_KEY == GOOD_SECRET
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        build(ENVIRONMENT="production", SECRET_KEY=GOOD_SECRET, CORS_ORIGINS="*")


def test_development_without_a_secret_gets_a_random_one():
    first, second = (build(ENVIRONMENT="development", SECRET_KEY="") for _ in range(2))
    assert len(first.SECRET_KEY) >= 32 and first.SECRET_KEY != second.SECRET_KEY


def test_demo_accounts_are_refused_in_production(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(RuntimeError, match="not allowed"):
        init_db.seed_demo()


def unreachable(*args):
    raise OperationalError("SELECT 1", {}, Exception(2003, "no route to 10.0.0.1"))


def outdated(*args):
    raise SchemaError("schema is at 0001")


@pytest.mark.parametrize("failure", [unreachable, outdated])
def test_startup_fails_without_a_usable_database(monkeypatch, failure):
    monkeypatch.setattr("app.main.assert_schema_current", failure)
    with pytest.raises((OperationalError, SchemaError)):
        with TestClient(app):
            pass


@pytest.mark.parametrize(
    ("failure", "status"), [(unreachable, "unavailable"), (outdated, "schema_mismatch")]
)
def test_not_ready_without_mysql_but_still_alive(client, monkeypatch, failure, status):
    monkeypatch.setattr(health, "assert_schema_current", failure)
    for path in ("/health/ready", "/health"):
        response = client.get(path)
        assert response.status_code == 503
        assert response.json()["detail"]["checks"]["mysql"]["status"] == status
        assert "10.0.0.1" not in response.text
    assert client.get("/health/live").status_code == 200


def test_ready_when_everything_works(client):
    body = client.get("/health/ready").json()
    assert body["status"] == "healthy"
    assert body["checks"]["redis"]["status"] == "ok"
    assert body["checks"]["outbox"]["status"] == "ok"


@pytest.fixture
def redis_down(monkeypatch):
    class Broken:
        def __getattr__(self, name):
            def fail(*args, **kwargs):
                raise redis.ConnectionError("down")

            return fail

    real = redis_client._client
    monkeypatch.setattr(redis.Redis, "ping", Broken().ping)
    redis_client._client = Broken()
    yield
    monkeypatch.undo()
    redis_client._client = real
    redis_client._next_attempt = 0.0
    assert redis_client.is_live_redis


@pytest.mark.qa("DBI-008", partial=("DBI-008",))
def test_redis_outage_degrades_but_does_not_stop_the_service(client, auth, redis_down, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")  # no per-process fallback
    body = client.get("/health/ready")
    assert (body.status_code, body.json()["status"]) == (200, "degraded")
    assert "MySQL" in body.json()["checks"]["redis"]["impact"]
    headers = auth(STUDENT)
    assert client.get(f"/api/v1/mentors/{MENTOR}", headers=headers).status_code == 200
    assert client.get("/api/v1/catalogues/skills").status_code == 200


@pytest.mark.qa("DBI-008", partial=("DBI-008",))
def test_nothing_stale_is_served_after_redis_returns(client, auth):
    """An update made during an outage could not clear the cache, so recovery must."""
    headers = auth(STUDENT)
    path = f"/api/v1/mentors/{MENTOR}"
    client.get(path, headers=headers)
    real, redis_client._client = redis_client._client, None
    redis_client._mark_down(redis.ConnectionError("down"))
    client.put("/api/v1/mentors/profile", json={"job_title": "New title"}, headers=auth(MENTOR))
    redis_client._client, redis_client._next_attempt = real, 0.0
    assert redis_client.is_live_redis
    assert client.get(path, headers=headers).json()["job_title"] == "New title"


def test_delayed_outbox_is_reported(client, monkeypatch):
    from tests.helpers import make_request

    make_request(STUDENT, MENTOR)
    monkeypatch.setattr(settings, "OUTBOX_DELAY_ALERT_SECONDS", -1)
    check = client.get("/health/ready").json()["checks"]["outbox"]
    assert check["status"] == "delayed" and "late" in check["impact"]


def test_admin_can_see_and_retry_failed_events(client, auth, db_session):
    from app.models.entities import NotificationOutbox
    from tests.conftest import ADMIN
    from tests.helpers import make_request

    make_request(STUDENT, MENTOR)
    db_session.query(NotificationOutbox).update({"delivery_status": "FAILED", "attempt_count": 5})
    db_session.commit()
    headers = auth(ADMIN)
    assert client.get("/api/v1/admin/outbox", headers=headers).json()["failed"] == 1
    retried = client.post("/api/v1/admin/outbox/retry-failed", headers=headers).json()
    assert retried == {"retried": 1}
    assert client.get("/api/v1/admin/outbox", headers=headers).json()["pending"] == 1


@pytest.mark.qa("PERF-002", partial=("PERF-002",))
def test_a_burst_larger_than_the_pool_does_not_stall(client, auth):
    """Used to block every worker thread until the pool timed out after 30 seconds."""
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic

    headers = auth(STUDENT)
    started = monotonic()
    with ThreadPoolExecutor(60) as callers:
        codes = list(
            callers.map(
                lambda _: client.get("/api/v1/students/profile", headers=headers).status_code,
                range(240),
            )
        )
    assert set(codes) == {200}
    assert monotonic() - started < 20
