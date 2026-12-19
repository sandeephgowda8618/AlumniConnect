"""Database migration command, run as a deployment step and never from application startup.

python -m app.db.migrate                 upgrade to the latest revision
python -m app.db.migrate --check         exit 1 unless the database is at the latest revision
python -m app.db.migrate --seed-reference   also add the starting catalogue
python -m app.db.migrate --seed-demo     also add demo accounts (refused in production)

Afterwards run python -m app.db.rebuild_projection to load Neo4j from MySQL.
"""

import argparse
import logging
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect, text

logger = logging.getLogger("alumniconnect.migrate")

BASELINE = "0001"
LOCK_NAME = "alumniconnect_migrate"
LOCK_TIMEOUT_SECONDS = 60


class SchemaError(RuntimeError):
    """The database schema is not in a state this version of the application can use."""


def alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parent / "migrations"))
    config.set_main_option("path_separator", "os")
    return config


def head_revision() -> str:
    head = ScriptDirectory.from_config(alembic_config()).get_current_head()
    if head is None:
        raise SchemaError("No migrations found")
    return head


def current_revision(engine: Engine) -> str | None:
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def assert_schema_current(engine: Engine) -> str:
    """Raise unless the database is reachable and at exactly the revision this code expects."""
    current, head = current_revision(engine), head_revision()
    if current != head:
        raise SchemaError(
            f"Database schema is at revision {current or 'none'} but this version needs {head}. "
            "Run: python -m app.db.migrate"
        )
    return head


def upgrade(engine: Engine, target: str = "head") -> str | None:
    """Upgrade the schema, first adopting a database that predates Alembic."""
    from app.models.entities import Base

    with engine.connect() as lock:
        # Two deploys must not run DDL at once. The lock belongs to this connection.
        if not lock.execute(
            text("SELECT GET_LOCK(:name, :timeout)"),
            {"name": LOCK_NAME, "timeout": LOCK_TIMEOUT_SECONDS},
        ).scalar():
            raise SchemaError("Another migration is still running")
        try:
            with engine.connect() as connection:
                config = alembic_config()
                config.attributes["connection"] = connection
                tables = set(inspect(connection).get_table_names())
                expected = set(Base.metadata.tables)
                revision = MigrationContext.configure(connection).get_current_revision()
                if revision is None and tables & expected:
                    missing = expected - tables
                    if missing:
                        raise SchemaError(
                            "This database has only some AlumniConnect tables, so it cannot be "
                            f"adopted safely. Missing: {', '.join(sorted(missing))}"
                        )
                    logger.info("Adopting existing database at baseline revision %s", BASELINE)
                    command.stamp(config, BASELINE)
                    connection.commit()  # keep it even if the next revision refuses the data
                command.upgrade(config, target)
                connection.commit()
        finally:
            lock.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": LOCK_NAME})
    return current_revision(engine)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Upgrade or check the AlumniConnect schema")
    parser.add_argument("--check", action="store_true", help="only verify the revision")
    parser.add_argument("--seed-reference", action="store_true", help="add the catalogue")
    parser.add_argument("--seed-demo", action="store_true", help="add demo accounts and data")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    from app.core.database import engine

    try:
        if args.check:
            print(f"Schema is current at revision {assert_schema_current(engine)}")
            return 0
        print(f"Schema upgraded to revision {upgrade(engine)}")
        if args.seed_reference:
            from app.db.init_db import seed_reference

            print("Catalogue added" if seed_reference() else "Catalogue already present")
        if args.seed_demo:
            from app.db.init_db import seed_demo

            print("Demo data added" if seed_demo() else "Demo data already present")
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
