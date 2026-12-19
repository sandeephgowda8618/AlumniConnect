"""Outbox delivery: claiming, retries, crashes, outages and projection."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.graph_client import GraphUnavailable, InMemoryGraphEngine
from app.models.entities import Notification, NotificationOutbox, StudentSkill
from app.repositories.notification_repository import NotificationRepository
from app.services import projection_service
from app.services.profile_service import ProfileService
from app.services.projection_service import project_everything, rebuild_projection
from app.workers import outbox_worker as worker_module
from app.workers.outbox_worker import PROJECTED_USERS, OutboxWorker
from tests.conftest import MENTOR, STUDENT
from tests.helpers import make_allocation, make_booking, make_request, race


def add_event(event_type="MENTORSHIP_REQUEST_SUBMITTED", payload=None, key="k", **values) -> int:
    with SessionLocal() as db:
        event = NotificationOutbox(
            aggregate_type="TEST",
            aggregate_id=1,
            event_type=event_type,
            payload_json=payload or {"mentor_user_id": MENTOR},
            dedupe_key=key,
            **values,
        )
        db.add(event)
        db.commit()
        return event.outbox_id


def read(outbox_id: int) -> NotificationOutbox:
    with SessionLocal() as db:
        return db.get_one(NotificationOutbox, outbox_id)


def inbox(**filters) -> int:
    with SessionLocal() as db:
        return db.query(Notification).filter_by(**filters).count()


@pytest.mark.qa("OUT-002", "OUT-006")
def test_worker_catches_up_and_tells_every_participant():
    make_booking(STUDENT, MENTOR)
    with SessionLocal() as db:
        waiting = db.query(NotificationOutbox).filter_by(delivery_status="PENDING").count()
    assert (waiting, inbox()) == (3, 0)
    assert OutboxWorker().process_pending_events() == 3
    assert inbox(recipient_user_id=STUDENT) == 2  # accepted, booked
    assert inbox(recipient_user_id=MENTOR) == 2  # submitted, booked
    assert OutboxWorker().process_pending_events() == 0


@pytest.mark.qa("OUT-005")
def test_two_workers_never_claim_the_same_event():
    for number in range(30):
        add_event(key=f"k{number}")
    claimed: list[int] = []

    def claim(db):
        ids = NotificationRepository(db).claim_outbox_events(limit=10, lease_seconds=60)
        db.commit()
        claimed.extend(ids)

    assert race(claim, claim, claim) == ["ok"] * 3
    # MySQL locks every due row while sorting, so a worker may come away empty this time.
    assert claimed and len(claimed) == len(set(claimed))
    with SessionLocal() as db:
        for _ in range(3):
            claim(db)
    assert len(claimed) == len(set(claimed)) == 30


@pytest.mark.qa("OUT-003")
def test_crash_after_delivery_does_not_notify_twice(monkeypatch):
    event_id = add_event()

    def crash(self, outbox_id):
        raise KeyboardInterrupt  # not an Exception: the process is gone, nothing is recorded

    with monkeypatch.context() as patch:
        patch.setattr(NotificationRepository, "mark_outbox_delivered", crash)
        with pytest.raises(KeyboardInterrupt):
            OutboxWorker().process_pending_events()
    assert (read(event_id).delivery_status, inbox()) == ("PROCESSING", 1)

    assert OutboxWorker().process_pending_events() == 0  # still leased to the dead worker
    with SessionLocal() as db:
        db.get_one(NotificationOutbox, event_id).next_attempt_at = datetime.utcnow()
        db.commit()
    assert OutboxWorker().process_pending_events() == 1
    assert (read(event_id).delivery_status, inbox()) == ("SENT", 1)


@pytest.mark.qa("OUT-004", "OUT-012")
def test_failures_back_off_and_stop_at_the_limit():
    event_id = add_event("NO_SUCH_EVENT")
    for attempt in range(1, settings.OUTBOX_MAX_RETRIES + 1):
        before = datetime.utcnow()
        assert OutboxWorker().process_pending_events() == 0
        event = read(event_id)
        assert event.attempt_count == attempt
        assert "NO_SUCH_EVENT" in event.last_error
        if attempt < settings.OUTBOX_MAX_RETRIES:
            assert event.delivery_status == "PENDING"
            wait = timedelta(seconds=settings.OUTBOX_RETRY_BASE_SECONDS * 2 ** (attempt - 1))
            assert wait <= event.next_attempt_at - before < wait + timedelta(seconds=5)
            assert OutboxWorker().process_pending_events() == 0  # not due yet
            assert read(event_id).attempt_count == attempt
            with SessionLocal() as db:
                db.get_one(NotificationOutbox, event_id).next_attempt_at = None
                db.commit()
    assert read(event_id).delivery_status == "FAILED"


def test_one_bad_event_does_not_block_the_rest():
    add_event("NO_SUCH_EVENT", key="bad")
    good = add_event(key="good")
    assert OutboxWorker().process_pending_events() == 1
    assert read(good).delivery_status == "SENT"


@pytest.mark.qa("DBI-010", "REC-007", partial=("REC-007",))
def test_neo4j_outage_delays_only_the_graph(monkeypatch):
    def unavailable(*args, **kwargs):
        raise GraphUnavailable("down")

    with monkeypatch.context() as patch:
        patch.setattr(worker_module, "project_user", unavailable)
        patch.setattr(projection_service, "project_user", unavailable)
        make_allocation(STUDENT, MENTOR)  # the business transaction still succeeds
        OutboxWorker().process_pending_events()
        with SessionLocal() as db:
            accepted = (
                db.query(NotificationOutbox)
                .filter_by(event_type="MENTORSHIP_REQUEST_ACCEPTED")
                .one()
            )
            assert (accepted.delivery_status, accepted.attempt_count) == ("PENDING", 0)
            accepted.next_attempt_at = None
            db.commit()
        assert inbox(recipient_user_id=STUDENT) == 1
    assert OutboxWorker().process_pending_events() == 1
    assert inbox(recipient_user_id=STUDENT) == 1


@pytest.mark.qa("OUT-007", partial=("OUT-007",))
def test_every_projected_event_type_is_supported():
    for event_type in PROJECTED_USERS:
        event = NotificationOutbox(outbox_id=1, event_type=event_type, payload_json={})
        OutboxWorker()._notify(None, event)  # raises UnsupportedEvent if there is no handler


@pytest.mark.qa("OUT-013")
def test_cancelled_request_notifies_the_mentor(db_session):
    from app.services.request_service import RequestService

    request_id = make_request(STUDENT, MENTOR)
    RequestService(db_session).cancel_request(request_id, STUDENT)
    OutboxWorker().process_pending_events()
    titles = [row[0] for row in db_session.query(Notification.title)]
    assert titles == ["New Mentorship Request", "Mentorship Request Cancelled"]


def edges(graph: InMemoryGraphEngine) -> set:
    return {(a, b, data["type"]) for a, b, data in graph.g.edges(data=True)}


@pytest.mark.xdist_group("neo4j")
@pytest.mark.qa("DBI-009", "PRO-009", partial=("PRO-009",))
def test_neo4j_matches_mysql_after_changes_and_after_a_rebuild(live_graph, db_session):
    make_allocation(STUDENT, MENTOR)
    service = ProfileService(db_session)
    service.add_student_skill(STUDENT, 9, "BEGINNER")
    removed = db_session.query(StudentSkill.skill_id).filter_by(student_user_id=STUDENT).first()[0]
    service.remove_student_skill(STUDENT, removed)
    service.add_mentor_skill(MENTOR, 12, "EXPERT", 3)
    service.remove_mentor_skill(MENTOR, 12)

    expected = InMemoryGraphEngine()
    project_everything(db_session, expected)

    def neo4j_edges() -> set:
        rows = live_graph.execute_query(
            "MATCH (a)-[r]->(b) WHERE a.application='AlumniConnect' RETURN "
            "labels(a)[0] AS a, a[toLower(labels(a)[0])+'Id'] AS a_id, type(r) AS type, "
            "labels(b)[0] AS b, b[toLower(labels(b)[0])+'Id'] AS b_id"
        )
        return {(f"{r['a']}:{r['a_id']}", f"{r['b']}:{r['b_id']}", r["type"]) for r in rows}

    assert (f"Student:{STUDENT}", f"Mentor:{MENTOR}", "MENTORED_BY") in edges(expected)
    assert neo4j_edges() == edges(expected)
    live_graph.execute_query("MATCH (n) DETACH DELETE n")
    assert neo4j_edges() == set()
    rebuild_projection(db_session)
    assert neo4j_edges() == edges(expected)


@pytest.mark.parametrize(
    ("event_type", "payload", "recipients"),
    [
        ("MENTORSHIP_REQUEST_REJECTED", {"student_user_id": STUDENT}, {STUDENT}),
        ("MENTOR_REVIEW_SUBMITTED", {"mentor_user_id": MENTOR, "rating": 4}, {MENTOR}),
        ("SESSION_FEEDBACK_SUBMITTED", {"recipient_user_id": MENTOR}, {MENTOR}),
        (
            "SESSION_OUTCOME_RECORDED",
            {"student_user_id": STUDENT, "mentor_user_id": MENTOR, "new_status": "COMPLETED"},
            {STUDENT},
        ),
    ],
)
def test_each_event_reaches_its_recipients(event_type, payload, recipients):
    add_event(event_type, payload)
    assert OutboxWorker().process_pending_events() == 1
    with SessionLocal() as db:
        assert {row[0] for row in db.query(Notification.recipient_user_id)} == recipients


def test_worker_keeps_running_through_a_mysql_outage(monkeypatch, tmp_path):
    heartbeat = tmp_path / "alive"
    monkeypatch.setattr(worker_module, "HEARTBEAT", heartbeat)
    worker = OutboxWorker(poll_interval=0)
    batches = iter([OperationalError("SELECT", {}, Exception(2013, "lost")), 1, 0])
    beats = []

    def process():
        beats.append(heartbeat.exists())
        batch = next(batches, None)
        if batch is None:
            worker.stop()
            return 0
        if isinstance(batch, Exception):
            raise batch
        return batch

    monkeypatch.setattr(worker, "process_pending_events", process)
    worker.run_forever()
    assert next(batches, "all used") == "all used"
    assert beats == [False, False, True, True]  # no heartbeat while MySQL is unavailable


def test_command_line_delivers_one_batch(monkeypatch, caplog):
    event_id = add_event()
    monkeypatch.setattr("sys.argv", ["outbox_worker", "--once"])
    worker_module.main()
    assert read(event_id).delivery_status == "SENT"
