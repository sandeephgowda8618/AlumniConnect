import json
import os
import sys
import pytest
from pathlib import Path
from sqlalchemy.engine import make_url

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))


def _configure_test_mysql_url() -> str:
    """Resolve and validate an isolated MySQL test database URL before app imports."""
    test_url = os.environ.get("TEST_DATABASE_URL")
    if test_url:
        parsed_test_url = make_url(test_url)
        if not parsed_test_url.drivername.startswith("mysql"):
            raise RuntimeError(
                "TEST_DATABASE_URL must use a MySQL dialect; SQLite and in-memory "
                "test databases are not supported."
            )
        if parsed_test_url.database != "alumniconnect_test":
            raise RuntimeError(
                "TEST_DATABASE_URL must target the isolated 'alumniconnect_test' database; "
                f"got '{parsed_test_url.database}'."
            )
        os.environ["DATABASE_URL"] = test_url
        return test_url

    from app.core.config import Settings

    base_settings = Settings()
    parsed = make_url(base_settings.DATABASE_URL)
    if not parsed.drivername.startswith("mysql"):
        raise RuntimeError(f"Test suite requires MySQL, got dialect '{parsed.drivername}'.")
    isolated_url = parsed.set(database="alumniconnect_test").render_as_string(hide_password=False)
    os.environ["DATABASE_URL"] = isolated_url
    return isolated_url


_TEST_DB_URL = _configure_test_mysql_url()

# pytest-xdist workers each get their own database and Redis prefix.
_WORKER = os.environ.get("PYTEST_XDIST_WORKER", "")
if _WORKER:
    _TEST_DB_URL = (
        make_url(_TEST_DB_URL)
        .set(database=f"alumniconnect_test_{_WORKER}")
        .render_as_string(hide_password=False)
    )
    os.environ["DATABASE_URL"] = _TEST_DB_URL
TEST_DATABASE = make_url(_TEST_DB_URL).database

# Settings is instantiated while resolving the base URL above. Update that
# singleton before database.py constructs its global SQLAlchemy engine, or the
# engine would keep the application's non-test URL despite the environment
# override.
from app.core.config import settings as _test_settings  # noqa: E402

_test_settings.DATABASE_URL = _TEST_DB_URL

_test_settings.REDIS_KEY_PREFIX = f"ac:test{_WORKER}:v1:"
# Workers share one Neo4j, so only tests using the live_graph fixture connect to it.
_test_settings.NEO4J_ENABLED = False

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.graph_client import Neo4jGraphEngine, graph_client  # noqa: E402
from app.core.redis_client import redis_client  # noqa: E402
from app.db.init_db import seed_demo  # noqa: E402
from app.db.migrate import upgrade  # noqa: E402
from app.main import app  # noqa: E402
from app.services.projection_service import load_local_graph, rebuild_projection  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "qa(*case_ids, partial=()): QA matrix cases this test verifies; partial lists those "
        "it covers only in part",
    )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Attach the QA cases to the report, which xdist carries to the main process."""
    report = (yield).get_result()
    report.qa = [
        (case_id, case_id in marker.kwargs.get("partial", ()))
        for marker in item.iter_markers("qa")
        for case_id in marker.args
    ]


_qa_results: dict[str, list[dict]] = {}


def pytest_runtest_logreport(report):
    if report.when == "call" or report.failed or report.skipped:
        for case_id, partial in getattr(report, "qa", ()):
            _qa_results.setdefault(case_id, []).append(
                {
                    "test": report.nodeid.split("[")[0],
                    "outcome": report.outcome,
                    "partial": partial,
                }
            )


def pytest_sessionfinish(session):
    """Save the outcome of every QA case for scripts/qa_status.py."""
    if _qa_results and not _WORKER:
        target = Path(os.environ.get("QA_RESULTS", "reports/qa-results.json"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(_qa_results, indent=2, sort_keys=True))


PASSWORD = "Password123!"
ADMIN, MENTOR, OTHER_MENTOR, STUDENT, OTHER_STUDENT = 1, 2, 3, 5, 6
EMAILS = {
    ADMIN: "admin@alumniconnect.edu",
    MENTOR: "rohit.verma@alumniconnect.edu",
    OTHER_MENTOR: "sneha.rao@alumniconnect.edu",
    STUDENT: "aarav.sharma@alumniconnect.edu",
    OTHER_STUDENT: "priya.patel@alumniconnect.edu",
}


@pytest.fixture(scope="session", autouse=True)
def migrated_schema():
    """Build the schema with the real migrations, so tests cover what deployments run."""
    server = create_engine(make_url(_TEST_DB_URL).set(database=""))
    with server.begin() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE}"))
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE} CHARACTER SET utf8mb4"))
    upgrade(engine)
    yield
    engine.dispose()
    if _WORKER:
        with server.begin() as connection:
            connection.execute(text(f"DROP DATABASE {TEST_DATABASE}"))
    server.dispose()


@pytest.fixture(autouse=True)
def clean_state(migrated_schema):
    """Start every test with only the demo data, in MySQL, Redis and the graph."""
    with engine.connect() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for table in Base.metadata.tables:
            if table != "role":  # roles come from a migration
                connection.execute(text(f"DELETE FROM `{table}`"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        connection.commit()
    seed_demo()
    redis_client.delete_by_pattern(f"{_test_settings.REDIS_KEY_PREFIX}*")
    with SessionLocal() as db:
        load_local_graph(db)
    yield


@pytest.fixture
def live_graph(monkeypatch):
    """The application's graph client, connected to the real Neo4j for one test."""
    monkeypatch.setattr(_test_settings, "NEO4J_ENABLED", True)
    previous = graph_client.engine
    graph_client.engine = Neo4jGraphEngine(graph_client)
    graph_client._next_attempt = 0.0
    assert graph_client.is_live, "Neo4j must be running; the in-memory graph is not a substitute"
    with SessionLocal() as db:
        rebuild_projection(db)
    yield graph_client
    graph_client.engine = previous
    graph_client._is_live = False


@pytest.fixture
def client():
    """HTTP client. Server faults come back as responses, as they would over the network."""
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def auth(client):
    """auth(user_id) signs in through the API and returns the request headers."""
    tokens: dict[int, str] = {}

    def headers(user_id: int) -> dict[str, str]:
        if user_id not in tokens:
            response = client.post(
                "/api/v1/auth/login", json={"email": EMAILS[user_id], "password": PASSWORD}
            )
            assert response.status_code == 200, response.text
            tokens[user_id] = response.json()["access_token"]
        return {"Authorization": f"Bearer {tokens[user_id]}"}

    return headers


@pytest.fixture
def db_session():
    """Yield a database session and close after the test."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
