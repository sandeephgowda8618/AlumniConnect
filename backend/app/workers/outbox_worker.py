"""AlumniConnect Outbox Worker

Delivers events that business transactions wrote to ``notification_outbox``: inbox
notifications, Neo4j projection and cache invalidation.

Delivery is at least once, and every effect is safe to repeat. Several workers can run
together: each claims its own rows with FOR UPDATE SKIP LOCKED in a short transaction
(Relational Design Specification 10.13). A claim is a lease, so events held by a worker
that died are picked up again when the lease runs out.

Run continuously with ``python -m app.workers.outbox_worker``, or once with ``--once``.
"""

import argparse
import logging
import signal
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.graph_client import GraphUnavailable
from app.db.migrate import assert_schema_current
from app.models.entities import NotificationOutbox
from app.repositories.notification_repository import NotificationRepository
from app.services.cache_service import CacheService
from app.services.projection_service import project_user

logger = logging.getLogger("alumniconnect.worker")

# Touched after every successful look at the outbox; the container health check reads its age.
HEARTBEAT = Path(tempfile.gettempdir()) / "outbox-worker.alive"

PROJECTED_USERS = {
    "MENTORSHIP_REQUEST_ACCEPTED": ("student_user_id", "mentor_user_id"),
    "PROFILE_CHANGED": ("user_id",),
}
CHANGES_MENTOR_CARD = {"MENTOR_REVIEW_SUBMITTED", "MENTORSHIP_REQUEST_ACCEPTED"}


class UnsupportedEvent(ValueError):
    """No handler exists. Reported as a failure so that it is noticed, never marked SENT."""


class OutboxWorker:
    def __init__(self, poll_interval: float | None = None):
        self.poll_interval = poll_interval or settings.OUTBOX_POLL_INTERVAL_SECONDS
        self._stop = threading.Event()

    def process_pending_events(self, batch_size: int | None = None) -> int:
        """Claim one batch and deliver each event in its own transaction."""
        with SessionLocal() as db:
            claimed = NotificationRepository(db).claim_outbox_events(
                limit=batch_size or settings.OUTBOX_BATCH_SIZE,
                lease_seconds=settings.OUTBOX_LEASE_SECONDS,
            )
            db.commit()
        return sum(self._deliver(outbox_id) for outbox_id in claimed)

    def _deliver(self, outbox_id: int) -> bool:
        with SessionLocal() as db:
            repo = NotificationRepository(db)
            event = repo.lock_claimed_event(outbox_id)
            if event is None:
                return False  # another worker took it over after the lease ran out
            try:
                self._notify(repo, event)
                # Keep the notification even if the graph has to wait for Neo4j.
                db.commit()
                self._project(db, event)
                repo.mark_outbox_delivered(outbox_id)
                db.commit()
                return True
            except GraphUnavailable as error:
                # An outage is not the event's fault, so it does not use up its retries.
                db.rollback()
                repo.postpone_outbox_event(outbox_id, str(error))
                db.commit()
                logger.warning("Event %s postponed: %s", outbox_id, error)
            except Exception as error:
                db.rollback()
                status = repo.mark_outbox_failed(outbox_id, f"{type(error).__name__}: {error}")
                db.commit()
                logger.exception("Event %s failed and is now %s", outbox_id, status)
            return False

    def _project(self, db, event: NotificationOutbox) -> None:
        payload: Dict[str, Any] = event.payload_json or {}
        for field in PROJECTED_USERS.get(event.event_type, ()):
            if payload.get(field):
                project_user(db, payload[field])
        if event.event_type in CHANGES_MENTOR_CARD and payload.get("mentor_user_id"):
            CacheService.invalidate_mentor_profile(payload["mentor_user_id"])
            CacheService.invalidate_all_recommendations()

    def _notify(self, repo: NotificationRepository, event: NotificationOutbox) -> None:
        """Add inbox rows. One per event and recipient, so a redelivery adds nothing."""
        payload: Dict[str, Any] = event.payload_json or {}
        event_type = event.event_type

        if event_type == "MENTORSHIP_REQUEST_SUBMITTED":
            mentor_id = payload.get("mentor_user_id")
            student_name = payload.get("student_name", "A student")
            if mentor_id:
                repo.create_notification(
                    recipient_user_id=mentor_id,
                    outbox_id=event.outbox_id,
                    title="New Mentorship Request",
                    body=f"{student_name} has submitted a mentorship request to you.",
                )

        elif event_type == "MENTORSHIP_REQUEST_ACCEPTED":
            student_id = payload.get("student_user_id")
            if student_id:
                repo.create_notification(
                    recipient_user_id=student_id,
                    outbox_id=event.outbox_id,
                    title="Mentorship Request Accepted!",
                    body="Your mentorship request has been accepted. You may now view open slots and book appointments.",
                )

        elif event_type == "MENTORSHIP_REQUEST_REJECTED":
            student_id = payload.get("student_user_id")
            reason = payload.get("reason", "Declined by mentor")
            if student_id:
                repo.create_notification(
                    recipient_user_id=student_id,
                    outbox_id=event.outbox_id,
                    title="Mentorship Request Update",
                    body=f"Your mentorship request was declined: {reason}",
                )

        elif event_type == "MENTORSHIP_REQUEST_CANCELLED":
            mentor_id = payload.get("mentor_user_id")
            student_name = payload.get("student_name", "A student")
            if mentor_id:
                repo.create_notification(
                    recipient_user_id=mentor_id,
                    outbox_id=event.outbox_id,
                    title="Mentorship Request Cancelled",
                    body=f"{student_name} cancelled their mentorship request.",
                )

        elif event_type == "BOOKING_CONFIRMED":
            student_id = payload.get("student_user_id")
            mentor_id = payload.get("mentor_user_id")
            starts_at = payload.get("starts_at", "")
            if student_id:
                repo.create_notification(
                    recipient_user_id=student_id,
                    outbox_id=event.outbox_id,
                    title="Booking Confirmed",
                    body=f"Your mentorship appointment is confirmed for {starts_at}.",
                )
            if mentor_id:
                repo.create_notification(
                    recipient_user_id=mentor_id,
                    outbox_id=event.outbox_id,
                    title="New Appointment Booked",
                    body=f"A mentee has booked your availability slot on {starts_at}.",
                )

        elif event_type == "BOOKING_CANCELLED":
            student_id = payload.get("student_user_id")
            mentor_id = payload.get("mentor_user_id")
            reason = payload.get("reason", "")
            msg = f"Mentorship appointment cancelled. Reason: {reason}"
            if student_id:
                repo.create_notification(
                    recipient_user_id=student_id,
                    outbox_id=event.outbox_id,
                    title="Booking Cancelled",
                    body=msg,
                )
            if mentor_id:
                repo.create_notification(
                    recipient_user_id=mentor_id,
                    outbox_id=event.outbox_id,
                    title="Booking Cancelled",
                    body=msg,
                )

        elif event_type == "SESSION_OUTCOME_RECORDED":
            student_id = payload.get("student_user_id")
            status = payload.get("status", "COMPLETED")
            if student_id:
                repo.create_notification(
                    recipient_user_id=student_id,
                    outbox_id=event.outbox_id,
                    title=f"Session Marked {status}",
                    body="Your mentor has recorded the discussion outcomes and skill evaluation. Please submit your feedback.",
                )

        elif event_type == "MENTOR_REVIEW_SUBMITTED":
            mentor_id = payload.get("mentor_user_id")
            rating = payload.get("rating", 5)
            if mentor_id:
                repo.create_notification(
                    recipient_user_id=mentor_id,
                    outbox_id=event.outbox_id,
                    title="New Review Received",
                    body=f"A mentee submitted a {rating}-star review for your mentorship session.",
                )

        elif event_type == "SESSION_FEEDBACK_SUBMITTED":
            recipient_id = payload.get("recipient_user_id")
            if recipient_id:
                repo.create_notification(
                    recipient_user_id=recipient_id,
                    outbox_id=event.outbox_id,
                    title="New Session Feedback",
                    body="The other participant submitted feedback for your completed session.",
                )

        elif event_type != "PROFILE_CHANGED":
            raise UnsupportedEvent(f"No handler for event type {event_type}")

    def run_once(self) -> int:
        return self.process_pending_events()

    def stop(self, *_signal) -> None:
        self._stop.set()

    def run_forever(self) -> None:
        logger.info("Outbox worker started, polling every %ss", self.poll_interval)
        while not self._stop.is_set():
            try:
                delivered = self.process_pending_events()
                HEARTBEAT.touch()
            except SQLAlchemyError:
                logger.exception("MySQL unavailable; trying again")
                delivered = 0
            if delivered:
                logger.info("Delivered %d event(s)", delivered)
            else:
                self._stop.wait(self.poll_interval)
        logger.info("Outbox worker stopped")


outbox_worker = OutboxWorker()


def main() -> None:
    parser = argparse.ArgumentParser(description="Deliver outbox events")
    parser.add_argument("--once", action="store_true", help="deliver one batch, then exit")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    assert_schema_current(engine)
    if args.once:
        logger.info("Delivered %d event(s)", outbox_worker.run_once())
        return
    signal.signal(signal.SIGTERM, outbox_worker.stop)
    signal.signal(signal.SIGINT, outbox_worker.stop)
    outbox_worker.run_forever()


if __name__ == "__main__":
    main()
