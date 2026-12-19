"""Migrations from an empty database and from both kinds of database made before them."""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.database import Base
from app.db import migrate
from app.db.migrate import SchemaError, alembic_config, assert_schema_current, head_revision
from tests.conftest import TEST_DATABASE

DB_DIR = Path(migrate.__file__).parent
SCRATCH = f"{TEST_DATABASE}_migration"
REFERENCE = f"{TEST_DATABASE}_reference"


@pytest.fixture
def databases():
    """make(name) creates an empty scratch database and returns an engine for it."""
    server = create_engine(make_url(settings.DATABASE_URL).set(database=""))
    made = []

    def make(name):
        with server.begin() as connection:
            connection.execute(text(f"DROP DATABASE IF EXISTS {name}"))
            connection.execute(text(f"CREATE DATABASE {name} CHARACTER SET utf8mb4"))
        made.append((name, create_engine(make_url(settings.DATABASE_URL).set(database=name))))
        return made[-1][1]

    yield make
    for name, engine in made:
        engine.dispose()
        with server.begin() as connection:
            connection.execute(text(f"DROP DATABASE {name}"))
    server.dispose()


def run_script(engine, filename):
    """Run a mysql-client script, as docker-compose used to."""
    import importlib

    split = importlib.import_module(
        "app.db.migrations.versions.0003_database_programs"
    ).split_statements
    with engine.connect() as connection:
        cursor = connection.connection.cursor()
        for statement in split((DB_DIR / filename).read_text()):
            cursor.execute(statement)
        connection.connection.commit()


def to_baseline(engine):
    """The tables exactly as create_all() built them before migrations existed."""
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "0001")
        connection.execute(text("DROP TABLE alembic_version"))
        connection.commit()


def describe(engine) -> dict[str, set]:
    queries = {
        "columns": "SELECT table_name, column_name, column_type, is_nullable, column_default, "
        "extra FROM information_schema.columns WHERE table_schema = DATABASE()",
        "indexes": "SELECT table_name, non_unique, GROUP_CONCAT(column_name ORDER BY "
        "seq_in_index) FROM information_schema.statistics WHERE table_schema = DATABASE() "
        "GROUP BY table_name, index_name, non_unique",
        "foreign_keys": "SELECT k.table_name, k.column_name, k.referenced_table_name, "
        "r.delete_rule FROM information_schema.key_column_usage k JOIN "
        "information_schema.referential_constraints r ON r.constraint_schema = k.table_schema "
        "AND r.constraint_name = k.constraint_name WHERE k.table_schema = DATABASE()",
        "checks": "SELECT constraint_name, check_clause FROM "
        "information_schema.check_constraints WHERE constraint_schema = DATABASE()",
        "triggers": "SELECT trigger_name, action_statement FROM information_schema.triggers "
        "WHERE trigger_schema = DATABASE()",
        "routines": "SELECT routine_name, routine_definition FROM information_schema.routines "
        "WHERE routine_schema = DATABASE()",
    }
    with engine.connect() as connection:
        found = {k: {tuple(row) for row in connection.execute(text(q))} for k, q in queries.items()}
    found["columns"] = {row for row in found["columns"] if row[0] in Base.metadata.tables}
    found["indexes"] = {row for row in found["indexes"] if row[0] in Base.metadata.tables}
    # Unnamed inline checks get a generated name, so compare those by content only.
    found["checks"] = {row[1] for row in found["checks"]}
    return found


def reference_schema(databases) -> dict[str, set]:
    engine = databases(REFERENCE)
    for name in ("schema", "views", "functions", "procedures", "triggers"):
        run_script(engine, f"{name}.sql")
    return describe(engine)


@pytest.mark.qa("DBI-004")
def test_empty_database_becomes_the_specified_schema(databases):
    engine = databases(SCRATCH)
    assert migrate.upgrade(engine) == head_revision() == assert_schema_current(engine)
    found, specified = describe(engine), reference_schema(databases)
    for part in specified:
        assert found[part] == specified[part], part
    assert len(Base.metadata.tables) == 25


@pytest.mark.qa("DBI-004")
def test_models_match_the_migrated_schema(databases):
    engine = databases(SCRATCH)
    migrate.upgrade(engine)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []


def insert_people(engine):
    with engine.begin() as connection:
        for statement in (
            "INSERT INTO role (role_id, role_code, role_name, is_active) "
            "VALUES (7, 'STUDENT', 'Kept as it was', 1)",
            "INSERT INTO department VALUES (1, 'CSE', 'Computing', 'PES')",
            "INSERT INTO user_account (user_id, role_id, email, password_hash, display_name, "
            "account_status, created_at, updated_at) VALUES "
            "(42, 7, 'old@example.edu', 'x', 'Old User', 'ACTIVE', NOW(), NOW())",
            "INSERT INTO student_profile (user_id, student_number, department_id, programme, "
            "batch_year) VALUES (42, 'S1', 1, 'B.Tech', 2020)",
        ):
            connection.execute(text(statement))


@pytest.mark.qa("DBI-004")
@pytest.mark.parametrize("origin", ["create_all", "docker_compose"])
def test_existing_database_is_upgraded_with_its_data(databases, origin):
    engine = databases(SCRATCH)
    if origin == "create_all":
        to_baseline(engine)
    else:
        run_script(engine, "schema.sql")
    insert_people(engine)
    migrate.upgrade(engine)
    with engine.connect() as connection:
        person = connection.execute(
            text(
                "SELECT u.email, r.role_id, r.role_name, s.student_number FROM user_account u "
                "JOIN role r USING (role_id) JOIN student_profile s USING (user_id)"
            )
        ).one()
        roles = connection.execute(text("SELECT COUNT(*) FROM role")).scalar()
    assert tuple(person) == ("old@example.edu", 7, "Kept as it was", "S1")
    assert roles == 3
    found, specified = describe(engine), reference_schema(databases)
    for part in specified:
        assert found[part] == specified[part], part


def test_withdrawn_slots_of_the_old_demo_data_become_blocked(databases):
    engine = databases(SCRATCH)
    to_baseline(engine)
    insert_people(engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO mentor_profile (user_id, alumni_department_id, job_title, years_experience, "
                "max_active_mentees, accepting_requests) VALUES (42, 1, 'Engineer', 1, 1, 1)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO mentor_availability (mentor_user_id, starts_at, ends_at, slot_status, "
                "created_at) VALUES (42, NOW(), NOW() + INTERVAL 1 HOUR, 'CANCELLED', NOW())"
            )
        )
    migrate.upgrade(engine)
    with engine.connect() as connection:
        statuses = connection.execute(text("SELECT slot_status FROM mentor_availability"))
        assert statuses.scalars().all() == ["BLOCKED"]


def test_conflicting_data_stops_the_upgrade_before_any_change(databases):
    engine = databases(SCRATCH)
    to_baseline(engine)
    insert_people(engine)
    with engine.begin() as connection:
        connection.execute(text("UPDATE user_account SET account_status = 'BROKEN'"))
    before = describe(engine)
    with pytest.raises(RuntimeError, match="chk_user_status"):
        migrate.upgrade(engine)
    assert describe(engine) == before
    with engine.begin() as connection:
        connection.execute(text("UPDATE user_account SET account_status = 'ACTIVE'"))
    assert migrate.upgrade(engine) == head_revision()


def test_interrupted_upgrade_can_be_resumed(databases):
    """MySQL cannot roll back DDL, so a half-finished revision must be safe to run again."""
    engine = databases(SCRATCH)
    migrate.upgrade(engine)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE booking DROP FOREIGN KEY fk_booking_allocation"))
        connection.execute(text("ALTER TABLE booking DROP INDEX uq_booking_active_slot"))
        connection.execute(text("UPDATE alembic_version SET version_num = '0001'"))
    migrate.upgrade(engine)
    assert describe(engine) == describe_fresh(databases)


def describe_fresh(databases):
    engine = databases(REFERENCE)
    migrate.upgrade(engine)
    return describe(engine)


def test_wrong_revision_or_partial_database_is_refused(databases):
    engine = databases(SCRATCH)
    with pytest.raises(SchemaError, match="revision none"):
        assert_schema_current(engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE role (role_id INT)"))
    with pytest.raises(SchemaError, match="Missing"):
        migrate.upgrade(engine)
