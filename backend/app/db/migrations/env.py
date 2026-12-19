"""Alembic environment. Uses the application's settings and ORM metadata."""

from alembic import context
from sqlalchemy import create_engine, pool

import app.models.entities  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import settings
from app.core.database import Base

if context.is_offline_mode():
    # 0002 inspects the live schema so it can adopt databases created before Alembic.
    raise RuntimeError("Offline (--sql) migrations are not supported; run against a database.")


def run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


supplied = context.config.attributes.get("connection")
if supplied is not None:
    run(supplied)
else:
    engine = create_engine(str(settings.DATABASE_URL), poolclass=pool.NullPool)
    with engine.connect() as conn:
        run(conn)
