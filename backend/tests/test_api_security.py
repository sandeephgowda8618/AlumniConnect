"""Black-box checks through HTTP: who may call what, and what errors give away."""

import re
from datetime import timedelta

import jwt
import pytest
from fastapi.routing import APIRoute

from app.core.config import settings
from app.core.security import create_access_token
from app.main import app
from app.services.profile_service import ProfileService
from tests.conftest import ADMIN, MENTOR, OTHER_MENTOR, OTHER_STUDENT, PASSWORD, STUDENT
from tests.helpers import make_request, make_session, make_slot, set_account

API = settings.API_V1_STR
PUBLIC = {
    ("GET", "/"),
    ("GET", "/health"),
    ("GET", "/health/live"),
    ("GET", "/health/ready"),
    ("GET", f"{API}/health"),
    ("POST", f"{API}/auth/login"),
    ("POST", f"{API}/auth/register/student"),
    ("POST", f"{API}/auth/register/mentor"),
    ("GET", f"{API}/catalogues/skills"),
    ("GET", f"{API}/catalogues/domains"),
    ("GET", f"{API}/catalogues/departments"),
    ("GET", f"{API}/catalogues/companies"),
    ("GET", f"{API}/reviews/mentor/{{mentor_id}}"),
}
ROLE_OF = {"require_student": STUDENT, "require_mentor": MENTOR, "require_admin": ADMIN}


def walk(routes, prefix=""):
    """Yield (path, route) for every API route, however routers are nested."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield prefix + route.path, route
        else:
            original = getattr(route, "original_router", None)
            context = getattr(route, "include_context", None)
            if original is not None:
                yield from walk(original.routes, prefix + getattr(context, "prefix", ""))


def role_required(route) -> int | None:
    from app.api import deps

    by_call = {getattr(deps, name): user for name, user in ROLE_OF.items()}
    for dependency in route.dependant.dependencies:
        if dependency.call in by_call:
            return by_call[dependency.call]
    return None


ROUTES = [
    (method, path, role_required(route))
    for path, route in walk(app.routes)
    for method in sorted(route.methods)
]


def concrete(path: str) -> str:
    return re.sub(r"\{\w+\}", "1", path)


def test_route_discovery_is_complete():
    """Guards the tests below: they would pass trivially if no routes were found."""
    documented = {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }
    found = {(method, path) for method, path, _ in ROUTES}
    assert len(documented) > 40
    assert documented <= found


@pytest.mark.qa("ID-008")
@pytest.mark.parametrize(("method", "path"), [r[:2] for r in ROUTES if r[:2] not in PUBLIC])
def test_every_private_route_needs_a_token(client, method, path):
    assert client.request(method, concrete(path), json={}).status_code == 401


@pytest.mark.qa("ID-008", "ADM-004")
def test_role_matrix(client, auth):
    wrong = []
    for method, path, owner in ROUTES:
        if owner is None:
            continue
        for user in (STUDENT, MENTOR, ADMIN):
            status = client.request(method, concrete(path), json={}, headers=auth(user)).status_code
            if (status == 403) != (user != owner):
                # The owner may still get 403 for record 1, which belongs to somebody else.
                if user == owner and "{" in path:
                    continue
                wrong.append((method, path, user, status))
    assert wrong == []


@pytest.mark.qa("ID-007")
@pytest.mark.parametrize(
    "token",
    [
        "not-a-token",
        create_access_token(STUDENT, "STUDENT", timedelta(seconds=-1)),
        create_access_token("5 OR 1=1", "STUDENT"),
        create_access_token("-5", "STUDENT"),
        create_access_token(999_999, "ADMINISTRATOR"),
        jwt.encode({"sub": "1", "role": "ADMINISTRATOR"}, "x" * 40, algorithm="HS256"),
        jwt.encode({"sub": "1", "role": "ADMINISTRATOR"}, None, algorithm="none"),
    ],
    ids=["garbage", "expired", "injected", "negative", "unknown", "forged", "unsigned"],
)
def test_bad_tokens_are_rejected(client, token):
    response = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


@pytest.mark.qa("ID-007")
def test_role_claim_in_the_token_is_not_trusted(client):
    token = create_access_token(STUDENT, "ADMINISTRATOR")
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get(f"{API}/admin/users", headers=headers).status_code == 403


@pytest.mark.qa("ID-009")
def test_suspension_ends_existing_sessions(client, auth):
    headers = auth(STUDENT)
    response = client.post(
        f"{API}/admin/users/{STUDENT}/status",
        json={"new_status": "SUSPENDED"},
        headers=auth(ADMIN),
    )
    assert response.status_code == 200
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 403
    assert (
        client.post(
            f"{API}/auth/login",
            json={"email": "aarav.sharma@alumniconnect.edu", "password": PASSWORD},
        ).status_code
        == 401
    )


@pytest.mark.qa("ID-010", "SES-006", "BKG-002", "BKG-013", "REQ-007")
def test_other_peoples_records_are_out_of_reach(client, auth):
    session_id = make_session(STUDENT, MENTOR)
    request_id = make_request(OTHER_STUDENT, MENTOR)
    slot_id = make_slot(OTHER_MENTOR)
    own = client.get(f"{API}/bookings/student", headers=auth(STUDENT)).json()[0]
    attempts = [
        ("GET", f"/sessions/{session_id}", OTHER_STUDENT, None),
        ("GET", f"/sessions/{session_id}", OTHER_MENTOR, None),
        ("POST", f"/sessions/{session_id}/outcome", OTHER_MENTOR, {"new_status": "COMPLETED"}),
        ("POST", f"/bookings/{own['booking_id']}/cancel", OTHER_STUDENT, {}),
        ("POST", f"/requests/{request_id}/cancel", STUDENT, {}),
        ("POST", f"/requests/{request_id}/accept", OTHER_MENTOR, {}),
        ("POST", f"/requests/{request_id}/reject", OTHER_MENTOR, {"decision": "REJECT"}),
        ("DELETE", f"/availability/{slot_id}", MENTOR, None),
        (
            "POST",
            "/bookings/",
            OTHER_STUDENT,
            {
                "availability_id": slot_id,
                "allocation_id": own["allocation_id"],
                "idempotency_key": "x",
            },
        ),
    ]
    for method, path, user, body in attempts:
        response = client.request(method, f"{API}{path}", json=body, headers=auth(user))
        assert response.status_code == 403, (method, path, user, response.text)


@pytest.mark.qa("ID-010")
def test_forged_actor_ids_in_the_body_are_ignored(client, auth):
    body = {
        "mentor_user_id": MENTOR,
        "domain_id": 1,
        "request_message": "Hi",
        "student_user_id": OTHER_STUDENT,
    }
    response = client.post(f"{API}/requests/", json=body, headers=auth(STUDENT))
    assert (response.status_code, response.json()["student_user_id"]) == (201, STUDENT)


def test_unexpected_errors_reveal_only_an_id(client, auth, monkeypatch, caplog):
    def explode(self, user_id):
        raise RuntimeError("password=hunter2 at 10.0.0.1")

    headers = auth(STUDENT)
    monkeypatch.setattr(ProfileService, "get_student_profile", explode)
    response = client.get(
        f"{API}/students/profile", headers={**headers, "Origin": "http://localhost:3000"}
    )
    assert response.status_code == 500
    assert "hunter2" not in response.text
    error_id = response.json()["error_id"]
    assert error_id in response.json()["detail"]
    assert any(error_id in r.getMessage() and r.exc_info for r in caplog.records)
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


@pytest.mark.qa(
    "ID-004",
    "ID-005",
    partial=(
        "ID-004",
        "ID-005",
    ),
)
@pytest.mark.parametrize(
    "change",
    [{"email": "plain"}, {"email": "a b@c.de"}, {"email": "a@b"}, {"email": ""}]
    + [{"password": "hunt3r!"}, {"password": "x" * 73}, {"display_name": "  "}]
    + [{"batch_year": 1}, {"student_number": "9" * 51}],
)
def test_invalid_registration_is_refused_without_echoing_it(client, change):
    body = {
        "email": "new@example.edu",
        "password": "Sup3rSecretValue",
        "display_name": "New",
        "student_number": "N1",
        "department_id": 1,
        "programme": "B.Tech",
        "batch_year": 2024,
    } | change
    response = client.post(f"{API}/auth/register/student", json=body)
    assert response.status_code == 422
    assert body["password"] not in response.text
    assert set(response.json()["detail"][0]) == {"loc", "msg", "type"}


@pytest.mark.qa("ID-001", "ID-002", "ID-003", "ID-006", partial=("ID-006",))
def test_registration_and_duplicates(client):
    student = {
        "email": "New.Student@Example.edu",
        "password": "Sup3rSecretValue",
        "display_name": "New",
        "student_number": "N1",
        "department_id": 1,
        "programme": "B.Tech",
        "batch_year": 2024,
        "career_goal": "Machine Learning",
    }
    assert client.post(f"{API}/auth/register/student", json=student).status_code == 201
    login = {"email": "new.student@example.edu", "password": student["password"]}
    assert client.post(f"{API}/auth/login", json=login).status_code == 200
    for variant in (student["email"], student["email"].upper(), f" {student['email']} "):
        copy = student | {"email": variant, "student_number": "N2"}
        assert client.post(f"{API}/auth/register/student", json=copy).status_code == 409
    same_number = student | {"email": "other@example.edu"}
    assert client.post(f"{API}/auth/register/student", json=same_number).status_code == 409
    no_department = student | {
        "email": "c@example.edu",
        "student_number": "N3",
        "department_id": 99,
    }
    assert client.post(f"{API}/auth/register/student", json=no_department).status_code == 400
    mentor = {
        "email": "new.mentor@example.edu",
        "password": student["password"],
        "display_name": "Mentor",
        "alumni_department_id": 1,
        "job_title": "Engineer",
        "years_experience": 3,
    }
    response = client.post(f"{API}/auth/register/mentor", json=mentor)
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    profile = client.get(f"{API}/mentors/profile", headers=headers).json()
    assert profile["max_active_mentees"] == 2


def test_password_guessing_is_blocked(client):
    body = {"email": "aarav.sharma@alumniconnect.edu", "password": "wrong"}
    codes = [client.post(f"{API}/auth/login", json=body).status_code for _ in range(12)]
    assert codes == [401] * settings.LOGIN_MAX_FAILURES + [429] * 2
    right = body | {"password": PASSWORD}
    assert client.post(f"{API}/auth/login", json=right).status_code == 429
    other = {"email": "priya.patel@alumniconnect.edu", "password": PASSWORD}
    assert client.post(f"{API}/auth/login", json=other).status_code == 200


def test_unknown_origins_get_no_cors_access(client):
    for path in ("/health/live", f"{API}/auth/me"):
        headers = client.get(path, headers={"Origin": "https://evil.example"}).headers
        assert "access-control-allow-origin" not in headers


@pytest.mark.qa("DBI-014", partial=("DBI-014",))
def test_public_mentor_views_hide_private_fields(client, auth):
    cards = client.get(f"{API}/mentors/directory", headers=auth(STUDENT)).json()
    cards += [client.get(f"{API}/mentors/{MENTOR}", headers=auth(STUDENT)).json()] * 2  # cached
    assert len(cards) >= 4
    for card in cards:
        assert card["email"] is None
        assert "password_hash" not in card and "alumni_identifier" not in card


@pytest.mark.qa("DBI-015", partial=("DBI-015",))
@pytest.mark.parametrize("value", ["' OR '1'='1", "'; DROP TABLE booking; --", "%", "\\"])
def test_injection_attempts_are_plain_text(client, auth, value):
    login = {"email": value, "password": value}
    assert client.post(f"{API}/auth/login", json=login).status_code == 401
    users = client.get(f"{API}/admin/users", params={"role": value}, headers=auth(ADMIN))
    assert (users.status_code, users.json()) == (200, [])
    logs = client.get(f"{API}/admin/audit", params={"entity_type": value}, headers=auth(ADMIN))
    assert (logs.status_code, logs.json()) == (200, [])


@pytest.mark.qa(
    "PRO-008",
    "ADM-003",
    partial=(
        "PRO-008",
        "ADM-003",
    ),
)
def test_bad_references_and_duplicates_are_client_errors(client, auth):
    skill = {"skill_id": 99_999, "proficiency_level": "EXPERT"}
    cases = [
        ("POST", "/students/skills", STUDENT, skill, 400),
        ("POST", "/students/skills", STUDENT, skill | {"skill_id": -1}, 400),
        ("POST", "/mentors/skills", MENTOR, skill, 400),
        ("POST", "/admin/catalogues/skills", ADMIN, {"skill_name": "Python"}, 409),
        ("POST", "/admin/catalogues/domains", ADMIN, {"domain_name": " "}, 422),
        ("POST", "/requests/", STUDENT,
         {"mentor_user_id": MENTOR, "domain_id": 999, "request_message": "Hi"}, 400),
        ("POST", f"/admin/users/{STUDENT}/status", ADMIN, {"new_status": "BANNED"}, 422),
        ("POST", f"/admin/users/{ADMIN}/status", ADMIN, {"new_status": "SUSPENDED"}, 409),
    ]  # fmt: skip
    for method, path, user, body, expected in cases:
        response = client.request(method, f"{API}{path}", json=body, headers=auth(user))
        assert response.status_code == expected, (path, response.text)


@pytest.mark.qa(
    "OUT-008",
    "OUT-009",
    "OUT-010",
    partial=(
        "OUT-008",
        "OUT-009",
    ),
)
def test_notifications_are_private_and_can_be_read(client, auth):
    from app.workers.outbox_worker import OutboxWorker

    make_request(STUDENT, MENTOR)
    OutboxWorker().process_pending_events()
    path = f"{API}/notifications/"
    note = client.get(path, headers=auth(MENTOR)).json()[0]
    assert client.get(path, headers=auth(OTHER_MENTOR)).json() == []
    routes = [(m, p) for m, p, _ in ROUTES if p.endswith("/read")]
    assert len(routes) == 1
    method, read_path = routes[0]
    read_path = read_path.replace("{notification_id}", str(note["notification_id"]))
    assert client.request(method, read_path, headers=auth(OTHER_MENTOR)).status_code == 404
    assert client.request(method, read_path, headers=auth(MENTOR)).status_code == 200
    unread = client.get(path, params={"unread_only": True}, headers=auth(MENTOR)).json()
    assert unread == []


@pytest.mark.qa("CAP-001", "CAP-002", "CAP-006", "CAP-014", "CAP-017", "OUT-011")
def test_recommendations_follow_mysql_at_once(client, auth):
    """The graph and the cache may suggest a mentor, but MySQL decides who is shown."""

    def suggested() -> set[int]:
        response = client.post(
            f"{API}/recommendations/discover", json={}, headers=auth(OTHER_STUDENT)
        )
        assert response.status_code == 200, response.text
        return {row["mentor_user_id"] for row in response.json()["results"]}

    def update(**values):
        response = client.put(f"{API}/mentors/profile", json=values, headers=auth(OTHER_MENTOR))
        assert response.status_code == 200, response.text

    assert OTHER_MENTOR in suggested()
    update(max_active_mentees=0)
    assert OTHER_MENTOR not in suggested()
    update(max_active_mentees=1)
    assert OTHER_MENTOR in suggested()
    update(accepting_requests=False)
    assert OTHER_MENTOR not in suggested()
    update(accepting_requests=True)
    assert OTHER_MENTOR in suggested()
    set_account(OTHER_MENTOR, "SUSPENDED")
    from app.services.cache_service import CacheService

    CacheService.invalidate_all_recommendations()
    assert OTHER_MENTOR not in suggested()
