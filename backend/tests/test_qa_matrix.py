"""QA matrix cases that go through the API and are not covered by the other modules."""

from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.database import SessionLocal
from app.core.graph_client import InMemoryGraphEngine, graph_client
from app.core.redis_client import redis_client
from app.models.entities import (
    AuditLog,
    MentorAllocation,
    MentorshipRequest,
    NotificationOutbox,
    RecommendationRun,
    SessionSkillAssessment,
)
from app.services.cache_service import CacheService
from app.services.recommendation_service import RecommendationService
from tests.conftest import ADMIN, MENTOR, OTHER_MENTOR, OTHER_STUDENT, STUDENT
from tests.helpers import (
    make_allocation,
    make_booking,
    make_request,
    make_session,
    make_slot,
    set_account,
    set_mentor,
    utc_in,
)

API = "/api/v1"
HTML = "<script>alert('x')</script> \u0928\u092e\u0938\u094d\u0924\u0947 \U0001f680"


@pytest.fixture
def call(client, auth):
    def send(user, method, path, body=None, expect=200, **params):
        response = client.request(
            method, f"{API}{path}", json=body, params=params, headers=auth(user)
        )
        assert response.status_code == expect, (method, path, body, response.text)
        return response.json() if response.content else None

    return send


def discover(call, student=OTHER_STUDENT, filters=None, **params):
    return call(student, "POST", "/recommendations/discover", filters or {}, **params)["results"]


def ids(results):
    return [row["mentor_user_id"] for row in results]


# --- Profiles ---


@pytest.mark.qa(
    "PRO-001",
    "PRO-010",
    partial=(
        "PRO-001",
        "PRO-010",
    ),
)
def test_student_profile_fields_change_independently(call):
    values = {
        "programme": "M.Tech",
        "expected_graduation_year": 2027,
        "career_goal": "Robotics",
        "bio": "New",
    }
    before = call(STUDENT, "GET", "/students/profile")
    for field, value in values.items():
        call(STUDENT, "PUT", "/students/profile", {field: value})
        before[field] = value
        assert call(STUDENT, "GET", "/students/profile") == before
    call(STUDENT, "PUT", "/students/profile", {"bio": None, "career_goal": ""})
    after = call(STUDENT, "GET", "/students/profile")
    assert (after["bio"], after["career_goal"]) == ("New", "")  # null means "not supplied"


@pytest.mark.qa("PRO-002", partial=("PRO-002",))
@pytest.mark.parametrize(
    "bad",
    [{"programme": ""}, {"programme": "x" * 121}, {"programme": 5}]
    + [{"expected_graduation_year": year} for year in (-1, 0, 1949, 2101, 2027.5, "soon")],
)
def test_invalid_profile_update_changes_nothing(call, bad):
    before = call(STUDENT, "GET", "/students/profile")
    call(STUDENT, "PUT", "/students/profile", {"bio": "changed"} | bad, expect=422)
    assert call(STUDENT, "GET", "/students/profile") == before


@pytest.mark.qa("PRO-003", "PRO-004")
@pytest.mark.parametrize(
    ("kind", "key", "listed", "first", "second", "invalid"),
    [
        ("skills", "skill_id", "skills", {"proficiency_level": "BEGINNER"},
         {"proficiency_level": "EXPERT"}, {"proficiency_level": "WIZARD"}),
        ("domains", "domain_id", "domain_interests", {"priority_order": 7},
         {"priority_order": 8}, {"priority_order": 0}),
    ],
)  # fmt: skip
def test_student_associations(call, kind, key, listed, first, second, invalid):
    path = f"/students/{kind}"

    def current():
        return {row[key]: row for row in call(STUDENT, "GET", "/students/profile")[listed]}

    target = next(i for i in range(1, 20) if i not in current())
    for values in (first, second):  # adding again replaces the details
        call(STUDENT, "POST", path, {key: target} | values, expect=201)
        assert current()[target].items() >= values.items()
    call(STUDENT, "POST", path, {key: target} | invalid, expect=422)
    call(STUDENT, "POST", path, {key: 9999} | first, expect=400)
    call(STUDENT, "DELETE", f"{path}/{target}", expect=204)
    assert target not in current()
    assert target in [row[key] for row in call(STUDENT, "GET", f"/catalogues/{kind}")]


@pytest.mark.qa("PRO-005", "CAP-005")
def test_mentor_profile_changes_reach_the_public_view(call):
    call(STUDENT, "GET", f"/mentors/{MENTOR}")  # cached
    for field, value in {
        "job_title": "Director",
        "years_experience": 11.5,
        "professional_summary": HTML,
        "max_active_mentees": 5,
    }.items():
        call(MENTOR, "PUT", "/mentors/profile", {field: value})
        assert call(MENTOR, "GET", "/mentors/profile")[field] == value
        public = call(STUDENT, "GET", f"/mentors/{MENTOR}")
        assert public[field] == value and public["email"] is None


# --- Capacity ---


@pytest.mark.qa("CAP-001", "CAP-002", "CAP-003", "CAP-004", "CAP-012")
def test_capacity_below_the_current_count_keeps_mentees_but_blocks_new_ones(call):
    make_allocation(STUDENT, MENTOR)
    make_allocation(OTHER_STUDENT, MENTOR, 2)
    waiting = make_request(OTHER_STUDENT, MENTOR, 3)
    for capacity, open_to_new in ((1, False), (2, False), (3, True)):
        call(MENTOR, "PUT", "/mentors/profile", {"max_active_mentees": capacity})
        assert (MENTOR in ids(discover(call))) is open_to_new
        if not open_to_new:
            call(MENTOR, "POST", f"/requests/{waiting}/accept", {}, expect=409)
        with SessionLocal() as db:
            assert db.query(MentorAllocation).filter_by(allocation_status="ACTIVE").count() == 2


@pytest.mark.qa("CAP-007", "CAP-015")
def test_waiting_and_repeated_requests_after_a_capacity_increase(call):
    set_mentor(MENTOR, max_active_mentees=1)
    first, second = make_request(STUDENT, MENTOR), make_request(OTHER_STUDENT, MENTOR)
    rejected = make_request(STUDENT, MENTOR, 2)
    call(
        MENTOR,
        "POST",
        f"/requests/{rejected}/reject",
        {"decision": "REJECT", "decision_reason": "Full"},
    )
    call(MENTOR, "POST", f"/requests/{first}/accept", {})
    call(MENTOR, "POST", f"/requests/{second}/accept", {}, expect=409)
    call(MENTOR, "PUT", "/mentors/profile", {"max_active_mentees": 2})
    call(MENTOR, "POST", f"/requests/{second}/accept", {})
    again = {"mentor_user_id": MENTOR, "domain_id": 2, "request_message": "Again"}
    assert call(STUDENT, "POST", "/requests/", again, expect=201)["request_id"] != rejected
    with SessionLocal() as db:
        assert db.get(MentorshipRequest, rejected).request_status == "REJECTED"


@pytest.mark.qa("CAP-016")
def test_capacity_does_not_override_opting_out(call):
    body = {"accepting_requests": False, "max_active_mentees": 9}
    call(MENTOR, "PUT", "/mentors/profile", body)
    assert MENTOR not in ids(discover(call))
    request = {"mentor_user_id": MENTOR, "domain_id": 1, "request_message": "Hi"}
    call(STUDENT, "POST", "/requests/", request, expect=409)


# --- Recommendations ---


@pytest.mark.qa("REC-001", "REC-002", "REC-003")
def test_scores_follow_the_weights_and_explain_real_matches(call):
    student = call(OTHER_STUDENT, "GET", "/students/profile")
    skills = {row["skill_name"] for row in student["skills"]}
    domains = {row["domain_name"] for row in student["domain_interests"]}
    results = discover(call, skip_cache=True)
    assert any(row["matched_skills"] for row in results)
    for row in results:
        mentor = call(STUDENT, "GET", f"/mentors/{row['mentor_user_id']}")
        assert set(row["matched_skills"]) == skills & {s["skill_name"] for s in mentor["skills"]}
        assert set(row["matched_domains"]) == domains & {
            d["domain_name"] for d in mentor["domain_expertises"]
        }
        weighted = (
            0.30 * row["skill_score"]
            + 0.20 * row["domain_score"]
            + 0.15 * row["experience_score"]
            + 0.20 * row["career_score"]
            + 0.15 * row["quality_score"]
        )
        assert row["overall_score"] == pytest.approx(weighted, abs=0.06)
    assert [row["rank_position"] for row in results] == list(range(1, len(results) + 1))
    assert discover(call, skip_cache=True) == results


@pytest.mark.qa("REC-003", "REC-005")
def test_ties_are_ordered_by_mentor_id(db_session, monkeypatch):
    from app.repositories.profile_repository import ProfileRepository

    service = RecommendationService(db_session)
    same = ProfileRepository(db_session).get_mentor_profile(MENTOR)
    monkeypatch.setattr(service.profile_repo, "get_mentor_profile", lambda mentor_id: same)
    monkeypatch.setattr(service.review_repo, "get_mentor_rating_stats", lambda mentor_id: (0, 0))
    monkeypatch.setattr(graph_client, "engine", InMemoryGraphEngine())
    results = service.get_recommendations_for_student(STUDENT, skip_cache=True)["results"]
    assert len({row["overall_score"] for row in results}) == 1
    assert len(results) > 1 and ids(results) == sorted(ids(results))


@pytest.mark.qa("REC-005")
def test_limit_boundaries_and_cache(call):
    everyone = discover(call, limit=50)
    assert len(everyone) > 1
    assert discover(call, limit=1) == everyone[:1]
    assert discover(call, limit=50) == everyone  # not the cached list of one
    for limit in (0, -1, 51, "many"):
        call(STUDENT, "POST", "/recommendations/discover", {}, expect=422, limit=limit)


@pytest.mark.qa("REC-004", "CAP-017")
def test_filters_combine_and_follow_changes(call):
    everyone = ids(discover(call))
    years = {m: call(STUDENT, "GET", f"/mentors/{m}")["years_experience"] for m in everyone}
    limit = sorted(years.values())[-1]
    cases = {
        "domain": {"domain_ids": [1]},
        "unknown": {"domain_ids": [9999]},
        "none": {"domain_ids": []},
        "exact years": {"min_years_experience": limit},
        "above": {"min_years_experience": limit + 0.1},
        "zero": {"min_years_experience": 0},
        "conflict": {"company_ids": [9999], "domain_ids": [1]},
    }
    found = {name: ids(discover(call, filters=filters)) for name, filters in cases.items()}
    assert found["unknown"] == found["above"] == found["conflict"] == []
    assert found["none"] == found["zero"] == everyone
    assert set(found["exact years"]) == {m for m, y in years.items() if y >= limit}
    assert found["domain"]
    call(STUDENT, "POST", "/recommendations/discover", {"domain_ids": ["x"]}, expect=422)

    gone = found["domain"][0]
    call(gone, "PUT", "/mentors/profile", {"max_active_mentees": 0})
    for filters in cases.values():  # every variant was cached
        assert gone not in ids(discover(call, filters=filters))


@pytest.mark.qa("CAP-018", partial=("CAP-018",))
def test_a_list_computed_before_a_change_is_not_cached_after_it(call, monkeypatch):
    original = CacheService.set_recommendations

    def slow_store(key, results, ttl=300):
        call(MENTOR, "PUT", "/mentors/profile", {"max_active_mentees": 0})
        original(key, results, ttl)

    with monkeypatch.context() as patch:
        patch.setattr(CacheService, "set_recommendations", staticmethod(slow_store))
        assert MENTOR in ids(discover(call))
    assert MENTOR not in ids(discover(call))


@pytest.mark.qa("REC-008")
def test_recommendations_belong_to_the_caller(call, db_session):
    forged = {"student_user_id": OTHER_STUDENT}
    run = call(STUDENT, "POST", "/recommendations/discover", forged, **forged, skip_cache=True)
    assert run["student_user_id"] == STUDENT
    assert db_session.get(RecommendationRun, run["run_id"]).student_user_id == STUDENT
    assert all("email" not in row for row in run["results"])


@pytest.mark.qa("DBI-007", partial=("DBI-007",))
def test_cache_lifetimes_and_rebuild(call):
    assert redis_client.is_live_redis
    pages = {
        "mentor:profile": (600, lambda: call(STUDENT, "GET", f"/mentors/{MENTOR}")),
        "catalog:skills": (3600, lambda: call(STUDENT, "GET", "/catalogues/skills")),
        "rec:student": (300, lambda: discover(call)),
    }
    for prefix, (lifetime, read) in pages.items():
        first = read()
        (key,) = redis_client.keys(redis_client.build_key(*prefix.split(":"), "*").replace(
            f"{prefix}:*", f"{prefix}*"))  # fmt: skip
        assert lifetime - 5 <= redis_client._client.ttl(key) <= lifetime
        redis_client.delete(key)
        assert read() == first


# --- Requests ---


@pytest.mark.qa("REQ-002", "REQ-006", "REQ-009", partial=("REQ-002",))
def test_request_text_and_lifecycle(call, db_session):
    body = {"mentor_user_id": MENTOR, "domain_id": 1, "request_message": HTML}
    for bad in ("", "   ", None, 5):
        call(STUDENT, "POST", "/requests/", body | {"request_message": bad}, expect=422)
    request = call(STUDENT, "POST", "/requests/", body, expect=201)
    assert request["request_message"] == HTML
    call(MENTOR, "POST", f"/requests/{request['request_id']}/cancel", {}, expect=403)
    call(OTHER_STUDENT, "POST", f"/requests/{request['request_id']}/cancel", {}, expect=403)
    call(STUDENT, "POST", f"/requests/{request['request_id']}/cancel", {})
    call(STUDENT, "POST", f"/requests/{request['request_id']}/cancel", {}, expect=409)

    # A finished request does not stop a new one for the same mentor and domain.
    second = call(STUDENT, "POST", "/requests/", body, expect=201)["request_id"]
    call(MENTOR, "POST", f"/requests/{second}/accept", {})
    accepted = db_session.get(MentorshipRequest, second)
    assert (accepted.request_status, accepted.decided_by_user_id) == ("ACCEPTED", MENTOR)
    assert accepted.decision_at is not None
    assert db_session.query(MentorAllocation).filter_by(request_id=second).count() == 1


@pytest.mark.qa("REQ-008")
def test_rejection_reason(call, db_session):
    request_id = make_request(STUDENT, MENTOR)
    call(
        MENTOR,
        "POST",
        f"/requests/{request_id}/reject",
        {"decision": "REJECT", "decision_reason": HTML},
    )
    row = db_session.get(MentorshipRequest, request_id)
    assert (row.request_status, row.decision_reason) == ("REJECTED", HTML)
    assert db_session.query(MentorAllocation).count() == 0


# --- Slots, bookings and sessions ---


@pytest.mark.qa("AVL-007", "AVL-001")
def test_students_see_only_future_open_slots(call):
    from tests.helpers import move_slot

    open_slot = make_slot(MENTOR, utc_in(days=30))
    started = make_slot(MENTOR, utc_in(days=31))
    move_slot(started, utc_in(minutes=-5))
    booked = make_booking(STUDENT, MENTOR).availability_id
    shown = {
        row["availability_id"]
        for row in call(STUDENT, "GET", f"/availability/mentor/{MENTOR}/open")
    }
    assert open_slot in shown and not shown & {started, booked}
    own = {row["availability_id"] for row in call(MENTOR, "GET", "/availability/mentor")}
    assert {open_slot, started, booked} <= own


@pytest.mark.qa("BKG-019", "BKG-010", partial=("BKG-010",))
def test_booking_type_and_key_partitions(call):
    body = {
        "availability_id": make_slot(MENTOR),
        "allocation_id": make_allocation(STUDENT, MENTOR),
        "idempotency_key": "key",
    }
    for bad in (
        {"booking_type": "LUNCH"},
        {"idempotency_key": ""},
        {"idempotency_key": "k" * 101},
        {"availability_id": 0},
    ):
        response = call(STUDENT, "POST", "/bookings/", body | bad,
                        expect=404 if "availability_id" in bad else 422)  # fmt: skip
        assert "detail" in response
    booked = call(STUDENT, "POST", "/bookings/", body | {"booking_type": "MOCK_INTERVIEW"}, 201)
    assert booked["booking_type"] == "MOCK_INTERVIEW"


OUTCOME = {
    "new_status": "COMPLETED",
    "discussion_summary": HTML,
    "performance_observations": "Clear",
    "improvement_areas": "Depth",
    "next_steps": "Practise",
    "preparation_recommendation": "Read",
    "skill_assessments": [
        {"skill_id": 1, "assessment_result": "PROFICIENT", "assessment_notes": "Good"},
        {"skill_id": 2, "assessment_result": "DEVELOPING", "assessment_notes": None},
    ],
}


@pytest.mark.qa("SES-002", "SES-004")
def test_complete_outcome_is_stored_and_invalid_ones_leave_nothing(call, db_session):
    path = f"/sessions/{make_session(STUDENT, MENTOR)}"
    for assessment, status in (
        ({"skill_id": 1, "assessment_result": "GENIUS"}, 422),
        ({"skill_id": 9999, "assessment_result": "PROFICIENT"}, 400),
    ):
        body = OUTCOME | {"skill_assessments": [OUTCOME["skill_assessments"][1], assessment]}
        call(MENTOR, "POST", f"{path}/outcome", body, expect=status)
        assert call(STUDENT, "GET", path)["session_status"] == "SCHEDULED"
        assert db_session.query(SessionSkillAssessment).count() == 0
        db_session.rollback()
    call(MENTOR, "POST", f"{path}/outcome", OUTCOME)
    seen = call(STUDENT, "GET", path)
    for field, value in OUTCOME.items():
        if field == "skill_assessments":
            stored = [{k: row[k] for k in value[0]} for row in seen[field]]
            assert sorted(stored, key=lambda row: row["skill_id"]) == value
        elif field != "new_status":
            assert seen[field] == value


@pytest.mark.qa(
    "SES-008",
    "SES-010",
    "REV-001",
    "REV-002",
    "REV-005",
    "SES-008A",
    partial=(
        "REV-001",
        "REV-002",
        "REV-005",
        "SES-008A",
    ),
)
@pytest.mark.parametrize("bad", [0, 6, -1, 4.5, "five"])
def test_ratings(call, db_session, bad):
    from app.workers.outbox_worker import OutboxWorker

    session_id = make_session(STUDENT, MENTOR, "COMPLETED")
    feedback = {"session_id": session_id, "comments": HTML}
    call(STUDENT, "POST", "/reviews/feedback", feedback | {"helpfulness_rating": bad}, 422)
    call(STUDENT, "POST", "/reviews/mentor-review", {"session_id": session_id, "rating": bad}, 422)
    call(STUDENT, "GET", f"/mentors/{MENTOR}")  # cached without a rating

    call(STUDENT, "POST", "/reviews/feedback", feedback | {"communication_rating": 1}, 201)
    call(STUDENT, "POST", "/reviews/feedback", feedback | {"communication_rating": 5}, 409)
    call(MENTOR, "POST", "/reviews/feedback", feedback, 201)  # ratings are optional
    review = {"session_id": session_id, "rating": 5, "review_text": HTML}
    call(STUDENT, "POST", "/reviews/mentor-review", review, 201)
    call(STUDENT, "POST", "/reviews/mentor-review", review | {"rating": 1}, 409)

    assert call(STUDENT, "GET", f"/mentors/{MENTOR}")["average_rating"] == 5
    (shown,) = call(STUDENT, "GET", f"/reviews/mentor/{MENTOR}")
    assert (shown["rating"], shown["review_text"]) == (5, HTML)
    while OutboxWorker().process_pending_events():
        pass
    titles = {
        user: [n["title"] for n in call(user, "GET", "/notifications/")]
        for user in (STUDENT, MENTOR)
    }
    assert titles[STUDENT].count("New Session Feedback") == 1
    assert titles[MENTOR].count("New Session Feedback") == 1
    assert titles[MENTOR].count("New Review Received") == 1


# --- Administration ---


@pytest.mark.qa("ADM-001")
def test_admin_lists_and_filters_users(call, db_session):
    set_account(OTHER_STUDENT, "SUSPENDED")
    everyone = call(ADMIN, "GET", "/admin/users")
    assert len(everyone) == db_session.execute(text("SELECT COUNT(*) FROM user_account")).scalar()
    assert not any("password" in key or "token" in key for row in everyone for key in row)
    for role in ("STUDENT", "MENTOR", "ADMINISTRATOR"):
        expected = [row["user_id"] for row in everyone if row["role"] == role]
        assert [row["user_id"] for row in call(ADMIN, "GET", "/admin/users", role=role)] == expected
    (suspended,) = call(ADMIN, "GET", "/admin/users", status_filter="SUSPENDED")
    assert suspended["user_id"] == OTHER_STUDENT
    assert call(ADMIN, "GET", "/admin/users", status_filter="nonsense") == []


@pytest.mark.qa("ADM-002", "ID-009")
def test_status_changes_are_audited_and_take_effect_at_once(call, client, auth):
    path, token = f"/admin/users/{STUDENT}/status", auth(STUDENT)
    write = {"bio": "Still here"}
    for status, works in (("SUSPENDED", 403), ("ACTIVE", 200), ("DEACTIVATED", 403)):
        call(ADMIN, "POST", path, {"new_status": status, "reason": f"to {status}"})
        for method, body in (("GET", None), ("PUT", write)):
            response = client.request(method, f"{API}/students/profile", json=body, headers=token)
            assert response.status_code == works
    call(ADMIN, "POST", "/admin/users/99999/status", {"new_status": "ACTIVE"}, expect=404)
    entries = call(ADMIN, "GET", "/admin/audit", entity_type="USER_ACCOUNT")
    changes = [
        (e["actor_user_id"], e["old_values"]["account_status"], e["new_values"]["reason"])
        for e in entries
    ]
    assert changes == [
        (ADMIN, "ACTIVE", "to DEACTIVATED"),
        (ADMIN, "SUSPENDED", "to ACTIVE"),
        (ADMIN, "ACTIVE", "to SUSPENDED"),
    ]


@pytest.mark.qa("ADM-003")
def test_catalogue_creation(call):
    call(STUDENT, "GET", "/catalogues/skills")  # cached
    created = call(ADMIN, "POST", "/admin/catalogues/skills", {"skill_name": "  Rust  "}, 201)
    assert created["skill_name"] == "Rust"
    names = [row["skill_name"] for row in call(STUDENT, "GET", "/catalogues/skills")]
    assert "Rust" in names
    for name, status in (("rust", 409), ("", 422), ("x" * 101, 422)):
        call(ADMIN, "POST", "/admin/catalogues/skills", {"skill_name": name}, status)


@pytest.mark.qa("ADM-005", partial=("ADM-005",))
def test_audit_listing_is_bounded_and_newest_first(call):
    make_session(STUDENT, MENTOR, "COMPLETED")
    for limit in (0, -1, 201):
        call(ADMIN, "GET", "/admin/audit", expect=422, limit=limit)
    entries = call(ADMIN, "GET", "/admin/audit", limit=200)
    times = [datetime.fromisoformat(entry["occurred_at"]) for entry in entries]
    assert len(entries) >= 3 and times == sorted(times, reverse=True)
    assert call(ADMIN, "GET", "/admin/audit", limit=1) == entries[:1]


@pytest.mark.qa("ADM-006", partial=("ADM-006",))
def test_reports_work_with_no_data_and_match_the_tables(call):
    reports = ["overview", "funnel", "mentor-ratings", "demand-supply", "capacity-utilization"]
    reports += ["cancellation-rates", "domain-requests"]
    set_mentor(MENTOR, max_active_mentees=0)
    for report in reports:
        call(ADMIN, "GET", f"/analytics/{report}")
    set_mentor(MENTOR, max_active_mentees=2)
    make_allocation(STUDENT, MENTOR)
    rows = {r["mentor_user_id"]: r for r in call(ADMIN, "GET", "/analytics/capacity-utilization")}
    assert float(rows[MENTOR]["utilization_percent"]) == 50
    assert rows[MENTOR]["current_active_mentees"] == 1


@pytest.mark.qa("DBI-013")
def test_high_impact_actions_are_audited(call, db_session):
    """The catalogue in section 10.3 of the Security and Authorization Design."""
    call(MENTOR, "DELETE", f"/availability/{make_slot(MENTOR)}", expect=204)
    booking = make_booking(STUDENT, MENTOR)
    call(STUDENT, "POST", f"/bookings/{booking.booking_id}/cancel", {"reason": "Ill"})
    for action in ("cancel", "reject"):
        actor = STUDENT if action == "cancel" else OTHER_MENTOR
        call(
            actor,
            "POST",
            f"/requests/{make_request(STUDENT, OTHER_MENTOR)}/{action}",
            {"decision": "REJECT"},
        )
    make_session(OTHER_STUDENT, OTHER_MENTOR, "NO_SHOW")
    found = {(row.entity_type, row.action, row.actor_user_id) for row in db_session.query(AuditLog)}
    assert found >= {
        ("MENTOR_AVAILABILITY", "WITHDRAWN", MENTOR),
        ("BOOKING", "CONFIRMED", STUDENT),
        ("BOOKING", "CANCELLED", STUDENT),
        ("MENTORSHIP_REQUEST", "ACCEPTED", MENTOR),
        ("MENTORSHIP_REQUEST", "CANCELLED", STUDENT),
        ("MENTORSHIP_REQUEST", "REJECTED", OTHER_MENTOR),
        ("MENTORSHIP_SESSION", "SESSION_OUTCOME_RECORDED", OTHER_MENTOR),
    }


# --- The database on its own ---


def rejected(db, statement, **values) -> bool:
    try:
        db.execute(text(statement), values)
        db.flush()
        return False
    except DBAPIError:
        return True
    finally:
        db.rollback()


@pytest.mark.qa("DBI-001")
def test_duplicates_and_orphans_are_rejected_by_mysql(db_session):
    make_session(STUDENT, MENTOR, "COMPLETED")
    keys = db_session.execute(
        text(
            "SELECT table_name, index_name, GROUP_CONCAT(column_name ORDER BY seq_in_index) "
            "FROM information_schema.statistics WHERE table_schema = DATABASE() "
            "AND non_unique = 0 GROUP BY table_name, index_name"
        )
    ).all()
    unique = {(table, columns) for table, _, columns in keys}
    assert unique >= {
        ("user_account", "email"),
        ("student_profile", "student_number"),
        ("mentor_allocation", "request_id"),
        ("booking", "idempotency_key"),
        ("booking", "active_availability_id"),
        ("mentorship_session", "booking_id"),
        ("mentor_review", "session_id"),
        ("student_skill", "student_user_id,skill_id"),
    }
    checked = 0
    for table in {name for name, _ in unique if name != "alembic_version"}:
        generated = "SELECT column_name FROM information_schema.columns WHERE table_schema="
        columns = db_session.execute(
            text(f"{generated}DATABASE() AND table_name=:t AND extra NOT LIKE '%GENERATED'"),
            {"t": table},
        ).scalars()
        names = ", ".join(f"`{name}`" for name in columns)
        if db_session.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar():
            copy = f"INSERT INTO `{table}` ({names}) SELECT {names} FROM `{table}` LIMIT 1"
            assert rejected(db_session, copy), table
            checked += 1
    assert checked > 12
    orphan = "INSERT INTO student_skill (student_user_id, skill_id, proficiency_level) VALUES "
    assert rejected(db_session, orphan + "(99999, 1, 'EXPERT')")


@pytest.mark.qa("DBI-002", "DBI-003", "DBI-006", "REQ-010", "SES-003", partial=("DBI-003",))
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE user_account SET account_status='BROKEN' WHERE user_id=5",
        "UPDATE mentor_profile SET max_active_mentees=-1 WHERE user_id=2",
        "UPDATE mentor_availability SET ends_at=starts_at",
        "UPDATE mentor_availability SET slot_status='MAYBE'",
        "UPDATE booking SET booking_status='MAYBE'",
        "UPDATE booking SET booking_type='LUNCH'",
        "UPDATE mentorship_session SET actual_end_at=actual_start_at - INTERVAL 1 MINUTE",
        "UPDATE mentorship_session SET session_status='SCHEDULED'",
        "UPDATE mentorship_session SET session_status='CANCELLED'",
        "UPDATE mentorship_request SET request_status='PENDING'",
        "UPDATE mentorship_request SET request_status='CANCELLED'",
        "INSERT INTO mentor_review (session_id, rating) SELECT session_id, 6 "
        "FROM mentorship_session",
        "DELETE FROM user_account WHERE user_id=5",
        "DELETE FROM mentorship_request",
        "DELETE FROM mentor_availability",
        "DELETE FROM booking",
        "DELETE FROM skill",
    ],
)
def test_invalid_direct_sql_is_rejected(db_session, statement):
    make_session(STUDENT, MENTOR, "COMPLETED")
    assert rejected(db_session, statement)


RECONCILIATION = {
    "booked slot without a confirmed booking": "SELECT COUNT(*) FROM mentor_availability a "
    "LEFT JOIN booking b ON b.availability_id=a.availability_id AND b.booking_status='CONFIRMED' "
    "WHERE a.slot_status='BOOKED' AND b.booking_id IS NULL",
    "confirmed booking without a booked slot": "SELECT COUNT(*) FROM booking b JOIN "
    "mentor_availability a USING (availability_id) "
    "WHERE b.booking_status='CONFIRMED' AND a.slot_status<>'BOOKED'",
    "booking without a session": "SELECT COUNT(*) FROM booking b LEFT JOIN mentorship_session s "
    "USING (booking_id) WHERE s.session_id IS NULL",
    "accepted request without an allocation": "SELECT COUNT(*) FROM mentorship_request r "
    "LEFT JOIN mentor_allocation a USING (request_id) "
    "WHERE (r.request_status='ACCEPTED') <> (a.allocation_id IS NOT NULL)",
}


@pytest.mark.qa("DBI-005", partial=("DBI-005",))
def test_stored_procedures_agree_with_the_services(db_session):
    """Run the whole lifecycle through SP01 to SP05, then check it as the services leave it."""
    slot, spare = make_slot(MENTOR), make_slot(MENTOR, utc_in(days=40))
    request_id = make_request(STUDENT, MENTOR)
    waiting = make_request(OTHER_STUDENT, MENTOR)
    set_mentor(MENTOR, max_active_mentees=1)

    def run(statement, **values):
        db_session.execute(text(statement), values)
        db_session.commit()

    accept = "CALL sp_accept_mentorship_request(:r, :m, :m)"
    assert rejected(db_session, accept, r=request_id, m=OTHER_MENTOR)
    run(accept, r=request_id, m=MENTOR)
    assert rejected(db_session, accept, r=waiting, m=MENTOR)  # full
    allocation = db_session.query(MentorAllocation.allocation_id).scalar()

    book = "CALL sp_create_booking(:s, :slot, 'MENTORSHIP', :a, :k, @booking)"
    assert rejected(db_session, book, s=OTHER_STUDENT, slot=slot, a=allocation, k="x")
    for number, target in enumerate((slot, spare)):
        run(book, s=STUDENT, slot=target, a=allocation, k=f"sp-{number}")
    assert rejected(db_session, book, s=STUDENT, slot=slot, a=allocation, k="again")

    bookings = [
        row[0] for row in db_session.execute(text("SELECT booking_id FROM booking ORDER BY 1"))
    ]
    assert rejected(
        db_session, "CALL sp_cancel_booking(:b, :u, 'x')", b=bookings[1], u=OTHER_STUDENT
    )
    run("CALL sp_cancel_booking(:b, :u, 'x')", b=bookings[1], u=STUDENT)
    session = db_session.execute(
        text("SELECT session_id FROM mentorship_session WHERE booking_id=:b"), {"b": bookings[0]}
    ).scalar()
    outcome = (
        "CALL sp_record_session_outcome(:s, :u, 'COMPLETED', NULL, NULL, 'a', 'b', 'c', 'd', 'e')"
    )
    review = "CALL sp_submit_mentor_review(:s, :u, 5, 'Good', @review)"
    assert rejected(db_session, review, s=session, u=STUDENT)  # not completed
    assert rejected(db_session, outcome, s=session, u=OTHER_MENTOR)
    run(outcome, s=session, u=MENTOR)
    run(review, s=session, u=STUDENT)
    assert rejected(db_session, review, s=session, u=STUDENT)

    for problem, query in RECONCILIATION.items():
        assert db_session.execute(text(query)).scalar() == 0, problem
    events = {row[0] for row in db_session.query(NotificationOutbox.event_type)}
    assert events >= {
        "MENTORSHIP_REQUEST_ACCEPTED",
        "BOOKING_CONFIRMED",
        "BOOKING_CANCELLED",
        "SESSION_OUTCOME_RECORDED",
        "MENTOR_REVIEW_SUBMITTED",
    }


def test_services_leave_no_inconsistent_rows(call, db_session):
    make_session(STUDENT, MENTOR, "COMPLETED")
    booking = make_booking(OTHER_STUDENT, OTHER_MENTOR)
    call(OTHER_STUDENT, "POST", f"/bookings/{booking.booking_id}/cancel", {})
    for problem, query in RECONCILIATION.items():
        assert db_session.execute(text(query)).scalar() == 0, problem
