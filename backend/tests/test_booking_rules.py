"""Booking, slot, request and session rules that do not need simultaneous callers."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.core import database
from app.core.errors import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.models.entities import (
    AuditLog,
    Booking,
    MentorAllocation,
    MentorAvailability,
    MentorshipRequest,
    MentorshipSession,
    NotificationOutbox,
)
from app.repositories.notification_repository import NotificationRepository
from app.services.availability_service import AvailabilityService
from app.services.booking_service import BookingService
from app.services.request_service import RequestService
from app.services.review_service import ReviewService
from app.services.session_service import SessionService
from tests.conftest import ADMIN, MENTOR, OTHER_MENTOR, OTHER_STUDENT, STUDENT
from tests.helpers import (
    make_allocation,
    make_booking,
    make_request,
    make_session,
    make_slot,
    move_slot,
    set_account,
    set_mentor,
    utc_in,
)


@pytest.fixture
def fail_outbox(monkeypatch):
    """Make the last write of every workflow fail."""

    def explode(self, **kwargs):
        raise OperationalError("INSERT INTO notification_outbox", {}, Exception(2013, "lost"))

    monkeypatch.setattr(NotificationRepository, "create_outbox_event", explode)


# --- Booking ---


@pytest.mark.qa("BKG-001", "SES-001")
def test_booking_reserves_slot_and_creates_one_session(db_session):
    booking = make_booking(STUDENT, MENTOR)
    assert db_session.get(MentorAvailability, booking.availability_id).slot_status == "BOOKED"
    sessions = db_session.query(MentorshipSession).filter_by(booking_id=booking.booking_id).all()
    assert [s.session_status for s in sessions] == ["SCHEDULED"]


@pytest.mark.qa("BKG-002")
def test_booking_needs_the_callers_own_matching_allocation(db_session):
    slot, others_slot = make_slot(MENTOR), make_slot(OTHER_MENTOR)
    ours = make_allocation(STUDENT, MENTOR)
    service = BookingService(db_session)
    with pytest.raises(NotFoundError):
        service.create_booking(STUDENT, slot, 999_999, idempotency_key="a")
    with pytest.raises(ForbiddenError):
        service.create_booking(OTHER_STUDENT, slot, ours, idempotency_key="b")
    with pytest.raises(ForbiddenError):
        service.create_booking(STUDENT, others_slot, ours, idempotency_key="c")
    assert db_session.query(Booking).count() == 0


@pytest.mark.qa("BKG-003")
@pytest.mark.parametrize("status", ["BOOKED", "BLOCKED", "EXPIRED"])
def test_only_open_slots_can_be_booked(db_session, status):
    slot, allocation = make_slot(MENTOR), make_allocation(STUDENT, MENTOR)
    db_session.query(MentorAvailability).filter_by(availability_id=slot).update(
        {"slot_status": status}
    )
    db_session.commit()
    with pytest.raises(ConflictError):
        BookingService(db_session).create_booking(STUDENT, slot, allocation, idempotency_key="a")


@pytest.mark.qa("BKG-003")
def test_a_started_slot_cannot_be_booked(db_session):
    slot, allocation = make_slot(MENTOR), make_allocation(STUDENT, MENTOR)
    move_slot(slot, utc_in(seconds=-1))
    with pytest.raises(ConflictError, match="past"):
        BookingService(db_session).create_booking(STUDENT, slot, allocation, idempotency_key="a")


@pytest.mark.qa("BKG-007")
def test_adjacent_bookings_do_not_conflict(db_session):
    start = utc_in(days=12)
    first = make_slot(MENTOR, start)
    second = make_slot(OTHER_MENTOR, start + timedelta(minutes=45))
    service = BookingService(db_session)
    service.create_booking(STUDENT, first, make_allocation(STUDENT, MENTOR), idempotency_key="a")
    service.create_booking(
        STUDENT, second, make_allocation(STUDENT, OTHER_MENTOR), idempotency_key="b"
    )
    assert db_session.query(Booking).count() == 2


@pytest.mark.qa("BKG-009", "BKG-010", partial=("BKG-010",))
def test_idempotency_key_belongs_to_one_booking_and_one_student(db_session):
    booking = make_booking(STUDENT, MENTOR)
    key = f"setup-{booking.availability_id}"
    other_slot = make_slot(MENTOR, utc_in(days=21))
    service = BookingService(db_session)
    with pytest.raises(ConflictError):
        service.create_booking(STUDENT, other_slot, booking.allocation_id, idempotency_key=key)
    # Replaying someone else's request must not hand over their booking.
    with pytest.raises(ConflictError):
        service.create_booking(
            OTHER_STUDENT, booking.availability_id, booking.allocation_id, idempotency_key=key
        )


@pytest.mark.qa("BKG-023")
def test_second_key_for_a_booked_slot_is_rejected(db_session):
    booking = make_booking(STUDENT, MENTOR)
    with pytest.raises(ConflictError):
        BookingService(db_session).create_booking(
            STUDENT, booking.availability_id, booking.allocation_id, idempotency_key="new"
        )


@pytest.mark.qa("BKG-011", "DBI-011", partial=("BKG-011",))
def test_booking_is_undone_when_the_outbox_write_fails(db_session, fail_outbox_after_setup):
    slot, allocation = fail_outbox_after_setup
    with pytest.raises(OperationalError):
        BookingService(db_session).create_booking(STUDENT, slot, allocation, idempotency_key="a")
    assert db_session.query(Booking).count() == 0
    assert db_session.query(MentorshipSession).count() == 0
    assert db_session.get(MentorAvailability, slot).slot_status == "OPEN"


@pytest.fixture
def fail_outbox_after_setup(request):
    prepared = make_slot(MENTOR), make_allocation(STUDENT, MENTOR)
    request.getfixturevalue("fail_outbox")
    return prepared


@pytest.mark.qa("BKG-012")
@pytest.mark.parametrize(
    ("seconds_from_cutoff", "allowed"), [(30, True), (-1, False), (-7200 - 60, False)]
)
def test_cancellation_cutoff(db_session, seconds_from_cutoff, allowed):
    booking = make_booking(STUDENT, MENTOR)
    move_slot(booking.availability_id, utc_in(hours=2, seconds=seconds_from_cutoff))
    service = BookingService(db_session)
    if allowed:
        assert service.cancel_booking(booking.booking_id, STUDENT, "x").booking_status == (
            "CANCELLED"
        )
    else:
        with pytest.raises(ConflictError, match="window closed"):
            service.cancel_booking(booking.booking_id, STUDENT, "x")


@pytest.mark.qa("BKG-013")
def test_only_participants_or_an_admin_cancel_and_only_once(db_session):
    booking_id = make_booking(STUDENT, MENTOR).booking_id
    service = BookingService(db_session)
    for outsider in (OTHER_STUDENT, OTHER_MENTOR):
        with pytest.raises(ForbiddenError):
            service.cancel_booking(booking_id, outsider, "x")
    service.cancel_booking(booking_id, ADMIN, "x")
    with pytest.raises(ConflictError):
        service.cancel_booking(booking_id, STUDENT, "x")


@pytest.mark.qa("BKG-014")
def test_cancelled_slot_reopens_and_can_be_booked_again(db_session):
    booking = make_booking(STUDENT, MENTOR)
    service = BookingService(db_session)
    service.cancel_booking(booking.booking_id, STUDENT, "x")
    assert db_session.get(MentorAvailability, booking.availability_id).slot_status == "OPEN"
    again = service.create_booking(
        STUDENT, booking.availability_id, booking.allocation_id, idempotency_key="again"
    )
    assert again.booking_id != booking.booking_id


@pytest.mark.qa("BKG-015", partial=("BKG-015",))
def test_cancellation_is_undone_when_the_outbox_write_fails(db_session, request):
    booking = make_booking(STUDENT, MENTOR)
    request.getfixturevalue("fail_outbox")
    with pytest.raises(OperationalError):
        BookingService(db_session).cancel_booking(booking.booking_id, STUDENT, "x")
    assert db_session.get(Booking, booking.booking_id).booking_status == "CONFIRMED"
    assert db_session.get(MentorAvailability, booking.availability_id).slot_status == "BOOKED"


@pytest.mark.qa("BKG-022")
def test_suspended_mentor_cannot_be_booked(db_session):
    slot, allocation = make_slot(MENTOR), make_allocation(STUDENT, MENTOR)
    set_account(MENTOR, "SUSPENDED")
    with pytest.raises(ConflictError):
        BookingService(db_session).create_booking(STUDENT, slot, allocation, idempotency_key="a")


@pytest.mark.qa("BKG-021", partial=("BKG-021",))
def test_ended_allocation_cannot_be_booked(db_session):
    slot, allocation = make_slot(MENTOR), make_allocation(STUDENT, MENTOR)
    db_session.query(MentorAllocation).filter_by(allocation_id=allocation).update(
        {"allocation_status": "ENDED", "ended_at": datetime.utcnow()}
    )
    db_session.commit()
    with pytest.raises(ConflictError):
        BookingService(db_session).create_booking(STUDENT, slot, allocation, idempotency_key="a")


# --- Availability ---


@pytest.mark.qa("AVL-003", "AVL-004")
@pytest.mark.parametrize(
    ("offset", "minutes", "allowed"),
    [(0, 60, False), (15, 15, False), (-30, 45, False), (45, 60, False), (-30, 120, False)]
    + [(60, 30, True), (-30, 30, True)],
)
def test_slot_overlap_boundaries(db_session, offset, minutes, allowed):
    start = utc_in(days=12)
    make_slot(MENTOR, start, 60)
    begin = start + timedelta(minutes=offset)
    service = AvailabilityService(db_session)
    if allowed:
        assert service.create_slot(MENTOR, begin, begin + timedelta(minutes=minutes))
    else:
        with pytest.raises(ConflictError):
            service.create_slot(MENTOR, begin, begin + timedelta(minutes=minutes))


@pytest.mark.qa("AVL-002")
@pytest.mark.parametrize(("start", "end"), [(1, 1), (2, 1), (-2, -1)])
def test_slot_interval_must_be_positive_and_in_the_future(db_session, start, end):
    with pytest.raises(DomainError):
        AvailabilityService(db_session).create_slot(MENTOR, utc_in(hours=start), utc_in(hours=end))


@pytest.mark.qa("AVL-006")
def test_withdrawing_a_slot(db_session):
    slot = make_slot(MENTOR)
    service = AvailabilityService(db_session)
    with pytest.raises(ForbiddenError):
        service.withdraw_slot(slot, OTHER_MENTOR)
    service.withdraw_slot(slot, MENTOR)
    with pytest.raises(NotFoundError):
        service.withdraw_slot(slot, MENTOR)


@pytest.mark.qa("AVL-006", "DBI-003", partial=("DBI-003",))
def test_withdrawing_keeps_a_slot_that_has_booking_history(db_session):
    booking = make_booking(STUDENT, MENTOR)
    service = AvailabilityService(db_session)
    with pytest.raises(ConflictError):
        service.withdraw_slot(booking.availability_id, MENTOR)
    BookingService(db_session).cancel_booking(booking.booking_id, STUDENT, "x")
    service.withdraw_slot(booking.availability_id, MENTOR)
    assert db_session.get(MentorAvailability, booking.availability_id).slot_status == "BLOCKED"


# --- Requests ---


@pytest.mark.qa("REQ-005")
def test_request_retry_returns_the_original(db_session):
    service = RequestService(db_session)
    first = service.submit_request(STUDENT, MENTOR, 1, "Hi", idempotency_key="k").request_id
    assert service.submit_request(STUDENT, MENTOR, 1, "Hi", idempotency_key="k").request_id == first
    for changed in ((STUDENT, MENTOR, 1, "Other"), (OTHER_STUDENT, MENTOR, 1, "Hi")):
        with pytest.raises(ConflictError):
            service.submit_request(*changed, idempotency_key="k")


@pytest.mark.qa("REQ-007")
@pytest.mark.parametrize("actor", [OTHER_MENTOR, STUDENT, ADMIN])
def test_only_the_addressed_mentor_decides(db_session, actor):
    request_id = make_request(STUDENT, MENTOR)
    service = RequestService(db_session)
    with pytest.raises(ForbiddenError):
        service.accept_request(request_id, actor)
    with pytest.raises(ForbiddenError):
        service.reject_request(request_id, actor)
    assert db_session.get(MentorshipRequest, request_id).request_status == "PENDING"


@pytest.mark.qa("REQ-010")
@pytest.mark.parametrize("final", ["accept", "reject", "cancel"])
def test_decided_requests_cannot_change(db_session, final):
    request_id = make_request(STUDENT, MENTOR)
    service = RequestService(db_session)
    actions = {
        "accept": lambda: service.accept_request(request_id, MENTOR),
        "reject": lambda: service.reject_request(request_id, MENTOR),
        "cancel": lambda: service.cancel_request(request_id, STUDENT),
    }
    actions[final]()
    for action in actions.values():
        with pytest.raises(ConflictError):
            action()


@pytest.mark.qa("REQ-013", "OUT-001", partial=("REQ-013",))
@pytest.mark.parametrize("action", ["accept", "reject"])
def test_decision_is_undone_when_the_outbox_write_fails(db_session, request, action):
    request_id = make_request(STUDENT, MENTOR)
    request.getfixturevalue("fail_outbox")
    service = RequestService(db_session)
    with pytest.raises(OperationalError):
        getattr(service, f"{action}_request")(request_id, MENTOR)
    assert db_session.get(MentorshipRequest, request_id).request_status == "PENDING"
    assert db_session.query(MentorAllocation).count() == 0
    assert db_session.query(AuditLog).count() == 0


@pytest.mark.qa("OUT-001")
def test_submission_is_undone_when_the_outbox_write_fails(db_session, fail_outbox):
    with pytest.raises(OperationalError):
        RequestService(db_session).submit_request(STUDENT, MENTOR, 1, "Hi")
    assert db_session.query(MentorshipRequest).count() == 0


@pytest.mark.qa("REQ-003", "REQ-015", "REQ-016", partial=("REQ-003",))
def test_mentor_state_gates_requests(db_session):
    request_id = make_request(STUDENT, MENTOR)
    service = RequestService(db_session)
    set_mentor(MENTOR, accepting_requests=False)
    with pytest.raises(ConflictError):
        service.submit_request(OTHER_STUDENT, MENTOR, 1, "Hi")
    with pytest.raises(ConflictError):
        service.accept_request(request_id, MENTOR)
    set_mentor(MENTOR, accepting_requests=True)
    set_account(MENTOR, "SUSPENDED")
    with pytest.raises(NotFoundError):
        service.submit_request(OTHER_STUDENT, MENTOR, 1, "Hi")
    with pytest.raises(ConflictError):
        service.accept_request(request_id, MENTOR)


@pytest.mark.qa(
    "CAP-003",
    "CAP-011",
    "CAP-015",
    "CAP-013",
    partial=(
        "CAP-011",
        "CAP-015",
        "CAP-013",
    ),
)
def test_capacity_boundary(db_session):
    first, second = make_request(STUDENT, MENTOR, 1), make_request(OTHER_STUDENT, MENTOR, 2)
    service = RequestService(db_session)
    set_mentor(MENTOR, max_active_mentees=0)
    with pytest.raises(ConflictError, match="capacity"):
        service.accept_request(first, MENTOR)
    set_mentor(MENTOR, max_active_mentees=1)
    service.accept_request(first, MENTOR)
    with pytest.raises(ConflictError, match="capacity"):
        service.accept_request(second, MENTOR)
    set_mentor(MENTOR, max_active_mentees=2)
    service.accept_request(second, MENTOR)


@pytest.mark.qa("DBI-018")
def test_ended_allocations_free_capacity(db_session):
    set_mentor(MENTOR, max_active_mentees=1)
    allocation = make_allocation(STUDENT, MENTOR)
    db_session.query(MentorAllocation).filter_by(allocation_id=allocation).update(
        {"allocation_status": "ENDED", "ended_at": datetime.utcnow()}
    )
    db_session.commit()
    assert make_allocation(OTHER_STUDENT, MENTOR)


@pytest.mark.qa("DBI-013", partial=("DBI-013",))
def test_decisions_are_audited_with_their_actor(db_session):
    make_session(STUDENT, MENTOR, "COMPLETED")
    actions = {(a.entity_type, a.action, a.actor_user_id) for a in db_session.query(AuditLog)}
    assert ("MENTORSHIP_REQUEST", "ACCEPTED", MENTOR) in actions
    assert ("MENTORSHIP_SESSION", "SESSION_OUTCOME_RECORDED", MENTOR) in actions


# --- Sessions, feedback and reviews ---


@pytest.mark.qa("SES-003")
@pytest.mark.parametrize("final", ["COMPLETED", "CANCELLED", "NO_SHOW"])
def test_session_outcome_is_final(db_session, final):
    session_id = make_session(STUDENT, MENTOR, final)
    for status in ("COMPLETED", "CANCELLED", "NO_SHOW"):
        with pytest.raises(ConflictError):
            SessionService(db_session).record_outcome(session_id, MENTOR, status)


@pytest.mark.qa("SES-005", "SES-006")
def test_session_outcome_actor_and_times(db_session):
    session_id = make_session(STUDENT, MENTOR)
    service = SessionService(db_session)
    for outsider in (OTHER_MENTOR, STUDENT):
        with pytest.raises(ForbiddenError):
            service.record_outcome(session_id, outsider, "COMPLETED")
    with pytest.raises(DomainError):
        service.record_outcome(
            session_id,
            MENTOR,
            "COMPLETED",
            actual_start=utc_in(hours=2),
            actual_end=utc_in(hours=1),
        )
    session = service.record_outcome(session_id, MENTOR, "COMPLETED")
    slot = session.booking.availability
    assert (session.actual_start_at, session.actual_end_at) == (slot.starts_at, slot.ends_at)


@pytest.mark.qa("SES-007", "REV-003")
def test_feedback_and_review_eligibility(db_session):
    session_id = make_session(STUDENT, MENTOR)
    service = ReviewService(db_session)
    with pytest.raises(ConflictError):
        service.submit_session_feedback(session_id, STUDENT, 5)
    with pytest.raises(ConflictError):
        service.submit_mentor_review(session_id, STUDENT, 5)
    SessionService(db_session).record_outcome(session_id, MENTOR, "COMPLETED")
    for outsider in (OTHER_STUDENT, OTHER_MENTOR, ADMIN):
        with pytest.raises(ForbiddenError):
            service.submit_session_feedback(session_id, outsider, 5)
    for outsider in (OTHER_STUDENT, MENTOR):
        with pytest.raises(ForbiddenError):
            service.submit_mentor_review(session_id, outsider, 5)
    service.submit_session_feedback(session_id, STUDENT, 5)
    service.submit_session_feedback(session_id, MENTOR, 4)
    service.submit_mentor_review(session_id, STUDENT, 5)


# --- Transaction retry ---


@pytest.mark.qa("DBI-012")
def test_a_deadlock_victim_is_run_again_a_limited_number_of_times(db_session, monkeypatch):
    monkeypatch.setattr(database.time, "sleep", lambda _seconds: None)

    class Service:
        db = db_session
        calls = 0
        failures = 2

        @database.workflow
        def run(self):
            self.calls += 1
            if self.calls <= self.failures:
                raise OperationalError("UPDATE x", {}, Exception(1213, "Deadlock found"))
            return "done"

    recovering = Service()
    assert (recovering.run(), recovering.calls) == ("done", 3)

    hopeless = Service()
    hopeless.failures = 99
    with pytest.raises(ConflictError, match="try again"):
        hopeless.run()
    assert hopeless.calls == database.WORKFLOW_ATTEMPTS


def test_every_workflow_leaves_an_outbox_event(db_session):
    make_session(STUDENT, MENTOR, "COMPLETED")
    events = [row[0] for row in db_session.query(NotificationOutbox.event_type)]
    assert sorted(events) == [
        "BOOKING_CONFIRMED",
        "MENTORSHIP_REQUEST_ACCEPTED",
        "MENTORSHIP_REQUEST_SUBMITTED",
        "SESSION_OUTCOME_RECORDED",
    ]


@pytest.mark.qa("BKG-018", partial=("BKG-018",))
def test_times_are_converted_to_utc_and_labelled_as_utc(client, auth):
    """Ten o'clock in India must come back as the same instant, not as ten o'clock UTC."""
    day = utc_in(days=12).date()
    body = {"starts_at": f"{day}T10:00:00+05:30", "ends_at": f"{day}T10:45:00+05:30"}
    created = client.post("/api/v1/availability/", json=body, headers=auth(MENTOR))
    assert created.status_code == 201, created.text
    assert created.json()["starts_at"] == f"{day}T04:30:00Z"
    listed = client.get("/api/v1/availability/mentor", headers=auth(MENTOR)).json()
    assert f"{day}T04:30:00Z" in [slot["starts_at"] for slot in listed]
