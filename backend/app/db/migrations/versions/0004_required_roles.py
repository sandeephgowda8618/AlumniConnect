"""required roles

Registration cannot work without these rows, so they are schema-level data, not demo data.

Revision ID: 0004
Revises: 0003
"""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

ROLES = [
    ("ADMINISTRATOR", "System Administrator", "Platform administration"),
    ("MENTOR", "Alumni Mentor", "Mentorship & mock interviews"),
    ("STUDENT", "Student Mentee", "Student exploring mentorship"),
]


def upgrade() -> None:
    # role_code is unique, so roles that already exist keep their id and wording.
    for code, name, description in ROLES:
        op.get_bind().execute(
            sa.text(
                "INSERT INTO role (role_code, role_name, description, is_active) "
                "SELECT :code, :name, :description, TRUE FROM DUAL "
                "WHERE NOT EXISTS (SELECT 1 FROM role WHERE role_code = :code)"
            ),
            {"code": code, "name": name, "description": description},
        )


def downgrade() -> None:
    raise NotImplementedError("Accounts reference these roles; they are never removed.")
