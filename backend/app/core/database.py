"""AlumniConnect Authoritative Relational Database Engine
Manages MySQL sessions, connection pooling and workflow transactions.
The schema itself belongs to app/db/migrations.
"""

import functools
import logging
import random
import time
from typing import Any, Callable, Generator, TypeVar
from sqlalchemy import create_engine, event
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from app.core.config import settings
from app.core.errors import ConflictError, DomainError

logger = logging.getLogger("alumniconnect.database")

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=0,  # app.core.admission admits one request per connection
    # Relational Design Specification 10.13. Under MySQL's default REPEATABLE READ, the read
    # that authenticates the caller fixes a snapshot, so a capacity or overlap check made
    # after waiting for a lock would still see the data from before the wait.
    isolation_level="READ COMMITTED",
)


@event.listens_for(engine, "connect")
def _use_utc(dbapi_connection, _record) -> None:
    """Application timestamps are UTC, so database defaults and triggers must be too."""
    with dbapi_connection.cursor() as cursor:
        cursor.execute("SET time_zone = '+00:00'")


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """FastAPI database dependency yielding an isolated transaction session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


F = TypeVar("F", bound=Callable[..., Any])

WORKFLOW_ATTEMPTS = 4
_LOCK_WAIT_TIMEOUT, _DEADLOCK = 1205, 1213
_DUPLICATE_KEY = 1062
_MISSING_PARENT = 1452
_CHECK_VIOLATED, _TRIGGER_REJECTED = 3819, 1644
_OUT_OF_RANGE, _TOO_LONG = 1264, 1406


def mysql_error_code(error: BaseException) -> int | None:
    arguments = getattr(getattr(error, "orig", None), "args", ())
    return arguments[0] if arguments and isinstance(arguments[0], int) else None


def as_domain_error(error: DBAPIError) -> DomainError | None:
    """Translate a constraint failure into a safe message, or None if it is a real fault."""
    code = mysql_error_code(error)
    if code == _DUPLICATE_KEY:
        return ConflictError("This record already exists")
    if code == _MISSING_PARENT:
        return DomainError("The request refers to a record that does not exist")
    if code in (_OUT_OF_RANGE, _TOO_LONG):
        return DomainError("A value is too long or out of range")
    if code in (_CHECK_VIOLATED, _TRIGGER_REJECTED):
        return ConflictError("This change is not allowed in the record's current state")
    if code in (_LOCK_WAIT_TIMEOUT, _DEADLOCK):
        return ConflictError("Another change is in progress. Please try again")
    return None


def workflow(method: F) -> F:
    """Run a service method as one transaction that owns ``self.db``.

    The method commits. If it loses a race (deadlock, lock timeout or duplicate key) it is
    run again from the start, where it sees the winner's committed row and either replays
    an idempotent result or raises the proper business error.
    """

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        self.db.rollback()  # drop anything read before the workflow began
        for attempt in range(1, WORKFLOW_ATTEMPTS + 1):
            try:
                return method(self, *args, **kwargs)
            except DBAPIError as error:
                self.db.rollback()
                retryable = mysql_error_code(error) in (
                    _DUPLICATE_KEY,
                    _DEADLOCK,
                    _LOCK_WAIT_TIMEOUT,
                )
                if retryable and attempt < WORKFLOW_ATTEMPTS:
                    logger.warning("%s lost a race, attempt %d", method.__qualname__, attempt)
                    time.sleep(random.uniform(0.01, 0.05) * attempt)  # nosec B311
                    continue
                domain_error = as_domain_error(error)
                if domain_error is None:
                    raise
                raise domain_error from error
            except Exception:
                self.db.rollback()
                raise

    return wrapper  # type: ignore[return-value]
