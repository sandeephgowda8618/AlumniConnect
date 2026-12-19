"""Dependency checks behind the readiness endpoint.

MySQL at the expected schema revision is required: without it no feature works. Redis,
Neo4j and the outbox worker are optional, and each has a defined reduced behaviour.
"""

import logging
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.graph_client import graph_client
from app.core.redis_client import redis_client
from app.db.migrate import SchemaError, assert_schema_current
from app.models.entities import NotificationOutbox

logger = logging.getLogger("alumniconnect.health")

IMPACT = {
    "redis": "No caching; reads are slower and come from MySQL",
    "neo4j": "Recommendations use this server's own copy of the graph; updates are queued",
    "outbox": "Bookings and requests still work; notifications and graph updates are late",
}


def outbox_summary(db) -> dict:
    """Queue depth for administrators and for the delay check."""
    rows = db.query(NotificationOutbox.delivery_status, func.count()).group_by(
        NotificationOutbox.delivery_status
    )
    counts = {status: count for status, count in rows}
    now = datetime.utcnow()
    oldest = (
        db.query(
            func.min(
                func.coalesce(NotificationOutbox.next_attempt_at, NotificationOutbox.created_at)
            )
        )
        .filter(NotificationOutbox.delivery_status.in_(("PENDING", "PROCESSING")))
        .scalar()
    )
    overdue = max((now - oldest).total_seconds(), 0.0) if oldest else 0.0
    return {
        "pending": counts.get("PENDING", 0),
        "processing": counts.get("PROCESSING", 0),
        "sent": counts.get("SENT", 0),
        "failed": counts.get("FAILED", 0),
        "oldest_overdue_seconds": round(overdue, 1),
        "delayed": timedelta(seconds=overdue)
        > timedelta(seconds=settings.OUTBOX_DELAY_ALERT_SECONDS),
    }


def readiness() -> tuple[bool, dict]:
    checks: dict[str, dict] = {}
    ready = False
    try:
        revision = assert_schema_current(engine)
        checks["mysql"] = {"status": "ok", "required": True, "schema_revision": revision}
        ready = True
    except SchemaError:
        logger.exception("Readiness: schema is not current")
        checks["mysql"] = {"status": "schema_mismatch", "required": True}
    except SQLAlchemyError:
        logger.exception("Readiness: MySQL check failed")
        checks["mysql"] = {"status": "unavailable", "required": True}

    checks["redis"] = {"status": "ok" if redis_client.ping() else "unavailable", "required": False}
    if not settings.NEO4J_ENABLED:
        checks["neo4j"] = {"status": "disabled", "required": False}
    else:
        checks["neo4j"] = {
            "status": "ok" if graph_client.ping() else "unavailable",
            "required": False,
        }

    checks["outbox"] = {"status": "unknown", "required": False}
    if ready:
        try:
            with SessionLocal() as db:
                summary = outbox_summary(db)
            if summary["delayed"]:
                checks["outbox"]["status"] = "delayed"
            else:
                checks["outbox"]["status"] = "failures" if summary["failed"] else "ok"
        except SQLAlchemyError:
            logger.exception("Readiness: outbox check failed")

    for name, impact in IMPACT.items():
        if checks[name]["status"] != "ok":
            checks[name]["impact"] = impact
    return ready, checks
