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

# Settings is instantiated while resolving the base URL above. Update that
# singleton before database.py constructs its global SQLAlchemy engine, or the
# engine would keep the application's non-test URL despite the environment
# override.
from app.core.config import settings as _test_settings  # noqa: E402

_test_settings.DATABASE_URL = _TEST_DB_URL

from app.core.database import Base, engine, SessionLocal  # noqa: E402
from app.db.init_db import init_db  # noqa: E402


@pytest.fixture(scope="function", autouse=True)
def setup_test_database():
    """Ensure isolated MySQL test database is seeded fresh before every test."""
    Base.metadata.drop_all(bind=engine)
    init_db()
    yield


@pytest.fixture
def db_session():
    """Yield a database session and close after the test."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
