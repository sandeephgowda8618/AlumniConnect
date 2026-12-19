"""Builders shared by the tests."""

import threading
from datetime import datetime, timedelta

from app.core.database import SessionLocal
from app.core.errors import DomainError
from app.models.entities import (
    Booking,
    MentorAllocation,
    MentorAvailability,
    MentorProfile,
    MentorshipSession,
    UserAccount,
)
from app.services.availability_service import AvailabilityService
from app.services.booking_service import BookingService
from app.services.request_service import RequestService
from app.services.session_service import SessionService


def utc_in(**delta) -> datetime:
    return (datetime.utcnow() + timedelta(**delta)).replace(microsecond=0)


def make_slot(mentor_id: int, starts_at: datetime | None = None, minutes: int = 45) -> int:
    starts_at = starts_at or utc_in(days=20)
    with SessionLocal() as db:
        slot = AvailabilityService(db).create_slot(
            mentor_id, starts_at, starts_at + timedelta(minutes=minutes)
        )
        return slot.availability_id


def make_request(student_id: int, mentor_id: int, domain_id: int = 1) -> int:
    with SessionLocal() as db:
        return RequestService(db).submit_request(student_id, mentor_id, domain_id, "Hi").request_id


def make_allocation(student_id: int, mentor_id: int, domain_id: int = 1) -> int:
    request_id = make_request(student_id, mentor_id, domain_id)
    with SessionLocal() as db:
        return RequestService(db).accept_request(request_id, mentor_id).allocation_id


def make_booking(student_id: int, mentor_id: int, **slot) -> Booking:
    """Returns a detached booking with booking_id, availability_id and allocation_id loaded."""
    slot_id, allocation_id = make_slot(mentor_id, **slot), make_allocation(student_id, mentor_id)
    with SessionLocal() as db:
        booking = BookingService(db).create_booking(
            student_id, slot_id, allocation_id, idempotency_key=f"setup-{slot_id}"
        )
        db.refresh(booking)
        db.expunge(booking)
        return booking


def make_session(student_id: int, mentor_id: int, status: str | None = None) -> int:
    booking = make_booking(student_id, mentor_id)
    with SessionLocal() as db:
        session_id = (
            db.query(MentorshipSession.session_id).filter_by(booking_id=booking.booking_id).scalar()
        )
        if status:
            SessionService(db).record_outcome(session_id, mentor_id, status)
        return session_id


def set_mentor(mentor_id: int, **values) -> None:
    with SessionLocal() as db:
        db.query(MentorProfile).filter_by(user_id=mentor_id).update(values)
        db.commit()


def set_account(user_id: int, status: str) -> None:
    with SessionLocal() as db:
        db.query(UserAccount).filter_by(user_id=user_id).update({"account_status": status})
        db.commit()


def move_slot(slot_id: int, starts_at: datetime) -> None:
    """Bypass the service, which refuses to publish a slot in the past."""
    with SessionLocal() as db:
        db.query(MentorAvailability).filter_by(availability_id=slot_id).update(
            {"starts_at": starts_at, "ends_at": starts_at + timedelta(minutes=45)}
        )
        db.commit()


def race(*actions) -> list[str]:
    """Run each action(db) at the same moment in its own session.

    Every thread first reads the database, as authentication does in a real request, because
    that read is what used to fix a stale snapshot. Returns "ok" or the error class name.
    """
    barrier = threading.Barrier(len(actions))
    results = ["not finished"] * len(actions)

    def run(index: int) -> None:
        with SessionLocal() as db:
            db.query(UserAccount).all()
            db.query(MentorAllocation).all()
            barrier.wait(timeout=10)
            try:
                actions[index](db)
                results[index] = "ok"
            except DomainError as error:
                results[index] = type(error).__name__
            except Exception as error:  # an unexpected fault must fail the test
                results[index] = f"FAULT {type(error).__name__}: {error}"

    threads = [threading.Thread(target=run, args=(i,)) for i in range(len(actions))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return results
