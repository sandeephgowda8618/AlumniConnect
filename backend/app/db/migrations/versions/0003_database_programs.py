"""views, functions, stored procedures and triggers

The SQL is a frozen copy in migrations/sql. To change a routine, edit app/db/*.sql, add a
new migration with its own copy, and leave this one alone.

Revision ID: 0003
Revises: 0002
"""

from pathlib import Path

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def split_statements(script: str) -> list[str]:
    """Split a mysql-client script, honouring DELIMITER, which the server does not know."""
    delimiter = ";"
    buffer: list[str] = []
    statements: list[str] = []

    def flush() -> None:
        statement = "\n".join(buffer).strip()
        if any(
            line.strip() and not line.strip().startswith("--") for line in statement.splitlines()
        ):
            statements.append(statement)
        buffer.clear()

    for line in script.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("DELIMITER "):
            flush()
            delimiter = stripped.split(None, 1)[1]
        elif stripped.endswith(delimiter) and not stripped.startswith("--"):
            buffer.append(line.rstrip()[: -len(delimiter)])
            flush()
        else:
            buffer.append(line)
    flush()
    return statements


def upgrade() -> None:
    # A raw cursor: routine bodies contain % and : characters that are not parameters.
    cursor = op.get_bind().connection.cursor()
    for name in ("views", "functions", "procedures", "triggers"):
        script = (SQL_DIR / f"0003_{name}.sql").read_text(encoding="utf-8")
        for statement in split_statements(script):
            cursor.execute(statement)


def downgrade() -> None:
    raise NotImplementedError("Restore earlier routine definitions with a new migration.")
