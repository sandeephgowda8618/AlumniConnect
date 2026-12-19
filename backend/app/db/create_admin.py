"""Create an administrator: ADMIN_PASSWORD=... python -m app.db.create_admin EMAIL "NAME"

Administrators cannot register through the API, and demo accounts are refused in production.
Without ADMIN_PASSWORD the password is asked for, so it stays out of shell history.
"""

import getpass
import os
import sys

from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.repositories.audit_repository import AuditRepository
from app.repositories.user_repository import UserRepository

MIN_PASSWORD_LENGTH = 12


def main(argv: list[str]) -> int:
    if len(argv) != 2 or "@" not in argv[0]:
        print(__doc__, file=sys.stderr)
        return 2
    email, name = argv
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password: ")
    if not MIN_PASSWORD_LENGTH <= len(password.encode()) <= 72:
        print(f"ERROR: use {MIN_PASSWORD_LENGTH} to 72 characters", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        users = UserRepository(db)
        role = users.get_role_by_code("ADMINISTRATOR")
        if role is None:
            print("ERROR: run python -m app.db.migrate first", file=sys.stderr)
            return 1
        if users.get_by_email(email):
            print("ERROR: an account with this email already exists", file=sys.stderr)
            return 1
        user = users.create_user(email, get_password_hash(password), name, role.role_id)
        AuditRepository(db).log_event("USER_ACCOUNT", user.user_id, "ADMIN_CREATED")
        db.commit()
        print(f"Administrator {user.email} created")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
