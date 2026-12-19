"""Simultaneous requests. Each race is repeated, because one lucky ordering proves nothing."""

from datetime import timedelta

import pytest

from app.core.database import SessionLocal
from app.models.entities import (
    Booking,
    MentorAllocation,
    MentorAvailability,
    MentorProfile,
    MentorReview,
    MentorshipRequest,
    MentorshipSession,
    NotificationOutbox,
    SessionFeedback,
    UserAccount,
)
from app.services.auth_service import AuthService
from app.services.availability_service import AvailabilityService
from app.services.booking_service import BookingService
from app.services.request_service import RequestService
from app.services.review_service import ReviewService
from app.services.session_service import SessionService
from tests.conftest import MENTOR, OTHER_MENTOR, OTHER_STUDENT, STUDENT
from tests.helpers import (
    make_allocation,
    make_booking,
    make_request,
    make_session,
    make_slot,
    race,
    set_mentor,
    utc_in,
)

repeat = pytest.mark.parametrize("round_number", range(5))


def count(model, **filters) -> int:
    with SessionLocal() as db:
        return db.query(model).filter_by(**filters).count()


def book(student, slot, allocation, key):
    return lambda db: BookingService(db).create_booking(
        student, slot, allocation, idempotency_key=key
    )


@repeat
@pytest.mark.qa("CAP-008")
def test_two_requests_compete_for_the_last_place(round_number):
    set_mentor(MENTOR, max_active_mentees=1)
    first, second = make_request(STUDENT, MENTOR), make_request(OTHER_STUDENT, MENTOR)
    results = race(
        lambda db: RequestService(db).accept_request(first, MENTOR),
        lambda db: RequestService(db).accept_request(second, MENTOR),
    )
    assert sorted(results) == ["ConflictError", "ok"]
    assert count(MentorAllocation, allocation_status="ACTIVE") == 1
    assert count(MentorshipRequest, request_status="PENDING") == 1


@repeat
@pytest.mark.qa("REQ-011")
def test_the_same_request_accepted_twice(round_number):
    request_id = make_request(STUDENT, MENTOR)
    results = race(*[lambda db: RequestService(db).accept_request(request_id, MENTOR)] * 3)
    assert sorted(results) == ["ConflictError", "ConflictError", "ok"]
    assert count(MentorAllocation) == 1
    assert count(NotificationOutbox, event_type="MENTORSHIP_REQUEST_ACCEPTED") == 1


@repeat
@pytest.mark.qa("REQ-014")
def test_cancel_against_accept(round_number):
    request_id = make_request(STUDENT, MENTOR)
    results = race(
        lambda db: RequestService(db).accept_request(request_id, MENTOR),
        lambda db: RequestService(db).cancel_request(request_id, STUDENT),
    )
    assert sorted(results) == ["ConflictError", "ok"]
    accepted = results[0] == "ok"
    assert count(MentorAllocation) == (1 if accepted else 0)
    assert count(MentorshipRequest, request_status="ACCEPTED" if accepted else "CANCELLED") == 1


@repeat
@pytest.mark.qa("CAP-009", partial=("CAP-009",))
def test_capacity_lowered_while_accepting(round_number):
    """Either order is valid, but an acceptance must never follow the reduction."""
    set_mentor(MENTOR, max_active_mentees=1)
    request_id = make_request(STUDENT, MENTOR)

    def lower(db):
        db.query(MentorProfile).filter_by(user_id=MENTOR).with_for_update().one()
        already = db.query(MentorAllocation).count()
        db.query(MentorProfile).filter_by(user_id=MENTOR).update({"max_active_mentees": 0})
        db.commit()
        seen.append(already)

    seen: list[int] = []
    results = race(lambda db: RequestService(db).accept_request(request_id, MENTOR), lower)
    assert results[1] == "ok"
    assert (results[0], seen) in [("ok", [1]), ("ConflictError", [0])]


@repeat
@pytest.mark.qa("BKG-004", "DBI-001", partial=("DBI-001",))
def test_two_students_book_the_same_slot(round_number):
    slot = make_slot(MENTOR)
    ours, theirs = make_allocation(STUDENT, MENTOR), make_allocation(OTHER_STUDENT, MENTOR)
    results = race(book(STUDENT, slot, ours, "race-a"), book(OTHER_STUDENT, slot, theirs, "race-b"))
    assert sorted(results) == ["ConflictError", "ok"]
    assert count(Booking, booking_status="CONFIRMED") == 1
    assert count(MentorshipSession) == 1


@repeat
@pytest.mark.qa("BKG-005")
def test_one_student_books_overlapping_slots_with_two_mentors(round_number):
    start = utc_in(days=12)
    slots = make_slot(MENTOR, start), make_slot(OTHER_MENTOR, start + timedelta(minutes=20))
    allocations = make_allocation(STUDENT, MENTOR), make_allocation(STUDENT, OTHER_MENTOR)
    results = race(
        book(STUDENT, slots[0], allocations[0], "race-a"),
        book(STUDENT, slots[1], allocations[1], "race-b"),
    )
    assert sorted(results) == ["ConflictError", "ok"]
    assert count(Booking, booking_status="CONFIRMED") == 1


@repeat
@pytest.mark.qa("BKG-006")
def test_one_mentor_overlapping_slots_two_students(round_number):
    """The service never publishes overlapping slots, so create them directly."""
    start = utc_in(days=12)
    with SessionLocal() as db:
        slots = [
            MentorAvailability(
                mentor_user_id=MENTOR,
                starts_at=start + timedelta(minutes=offset),
                ends_at=start + timedelta(minutes=offset + 45),
            )
            for offset in (0, 20)
        ]
        db.add_all(slots)
        db.commit()
        first, second = [slot.availability_id for slot in slots]
    ours, theirs = make_allocation(STUDENT, MENTOR), make_allocation(OTHER_STUDENT, MENTOR)
    results = race(
        book(STUDENT, first, ours, "race-a"), book(OTHER_STUDENT, second, theirs, "race-b")
    )
    assert sorted(results) == ["ConflictError", "ok"]


@repeat
@pytest.mark.qa("BKG-008")
def test_simultaneous_retries_create_one_booking(round_number):
    slot, allocation = make_slot(MENTOR), make_allocation(STUDENT, MENTOR)
    assert race(*[book(STUDENT, slot, allocation, "same-key")] * 4) == ["ok"] * 4
    assert count(Booking) == 1
    assert count(NotificationOutbox, event_type="BOOKING_CONFIRMED") == 1


@repeat
@pytest.mark.qa("BKG-020")
def test_withdraw_against_booking(round_number):
    slot, allocation = make_slot(MENTOR), make_allocation(STUDENT, MENTOR)
    results = race(
        book(STUDENT, slot, allocation, "race"),
        lambda db: AvailabilityService(db).withdraw_slot(slot, MENTOR),
    )
    assert results in (["ok", "ConflictError"], ["NotFoundError", "ok"])
    booked = results[0] == "ok"
    assert count(Booking) == (1 if booked else 0)
    assert count(MentorAvailability, availability_id=slot) == (1 if booked else 0)


@repeat
@pytest.mark.qa("AVL-005", "DBI-017")
def test_overlapping_slots_published_together(round_number):
    start = utc_in(days=12)
    results = race(
        *[
            lambda db, offset=offset: AvailabilityService(db).create_slot(
                MENTOR,
                start + timedelta(minutes=offset),
                start + timedelta(minutes=offset + 45),
            )
            for offset in (0, 15, 30)
        ]
    )
    assert sorted(results) == ["ConflictError", "ConflictError", "ok"]


@repeat
@pytest.mark.qa("BKG-013", partial=("BKG-013",))
def test_both_participants_cancel_together(round_number):
    booking_id = make_booking(STUDENT, MENTOR).booking_id
    results = race(
        lambda db: BookingService(db).cancel_booking(booking_id, STUDENT, "a"),
        lambda db: BookingService(db).cancel_booking(booking_id, MENTOR, "b"),
    )
    assert sorted(results) == ["ConflictError", "ok"]
    assert count(NotificationOutbox, event_type="BOOKING_CANCELLED") == 1


@repeat
def test_cancel_against_recording_an_outcome(round_number):
    session_id = make_session(STUDENT, MENTOR)
    with SessionLocal() as db:
        booking_id = db.get(MentorshipSession, session_id).booking_id
    results = race(
        lambda db: BookingService(db).cancel_booking(booking_id, STUDENT, "a"),
        lambda db: SessionService(db).record_outcome(session_id, MENTOR, "COMPLETED"),
    )
    assert sorted(results) == ["ConflictError", "ok"]


@repeat
@pytest.mark.qa("ID-011")
def test_same_email_registered_together(round_number):
    def register(number):
        return lambda db: AuthService(db).register_student(
            "new.person@example.edu", "Password123!", "New", number, 1, "B.Tech", 2024
        )

    assert sorted(race(register("N1"), register("N2"))) == ["ConflictError", "ok"]
    assert count(UserAccount, email="new.person@example.edu") == 1


@repeat
@pytest.mark.qa("REQ-004", partial=("REQ-004",))
def test_same_request_submitted_together(round_number):
    results = race(*[lambda db: RequestService(db).submit_request(STUDENT, MENTOR, 1, "Hi")] * 3)
    assert sorted(results) == ["ConflictError", "ConflictError", "ok"]
    assert count(MentorshipRequest) == 1


@repeat
@pytest.mark.qa("REQ-005")
def test_simultaneous_retries_create_one_request(round_number):
    def submit(db):
        RequestService(db).submit_request(STUDENT, MENTOR, 1, "Hi", idempotency_key="same")

    assert race(*[submit] * 4) == ["ok"] * 4
    assert count(MentorshipRequest) == 1


@repeat
@pytest.mark.qa("REV-004")
def test_review_submitted_twice_together(round_number):
    session_id = make_session(STUDENT, MENTOR, "COMPLETED")
    results = race(*[lambda db: ReviewService(db).submit_mentor_review(session_id, STUDENT, 5)] * 3)
    assert sorted(results) == ["ConflictError", "ConflictError", "ok"]
    assert count(MentorReview) == 1


@repeat
@pytest.mark.qa("SES-009")
def test_feedback_submitted_twice_together(round_number):
    session_id = make_session(STUDENT, MENTOR, "COMPLETED")
    results = race(
        *[lambda db: ReviewService(db).submit_session_feedback(session_id, STUDENT, 5)] * 3
    )
    assert sorted(results) == ["ConflictError", "ConflictError", "ok"]
    assert count(SessionFeedback) == 1


@pytest.mark.qa(
    "PERF-007",
    "DBI-012",
    partial=(
        "PERF-007",
        "DBI-012",
    ),
)
def test_many_simultaneous_bookings_with_one_mentor():
    """Contention on one mentor row ends in success for every non-conflicting booking."""
    start = utc_in(days=12)
    allocation = make_allocation(STUDENT, MENTOR)
    slots = [make_slot(MENTOR, start + timedelta(hours=i)) for i in range(8)]
    results = race(*[book(STUDENT, slot, allocation, f"many-{slot}") for slot in slots])
    assert results == ["ok"] * 8
    assert count(Booking, booking_status="CONFIRMED") == 8
