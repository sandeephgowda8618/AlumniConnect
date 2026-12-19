"""Temporary block after repeated failed sign-ins (password guessing)."""

import hashlib

from app.core.config import settings
from app.core.errors import DomainError
from app.core.redis_client import redis_client


class TooManyAttempts(DomainError):
    status_code = 429


class LoginGuard:
    """Counts failures per account and client address, so one person's failures from one
    place do not lock the account's owner out everywhere else."""

    def __init__(self, email: str, client: str):
        identity = f"{email.strip().lower()}|{client}"
        digest = hashlib.sha256(identity.encode()).hexdigest()[:32]
        self.key = redis_client.build_key("auth", "login_failures", digest)

    def check(self) -> None:
        if redis_client.read_counter(self.key) >= settings.LOGIN_MAX_FAILURES:
            minutes = max(settings.LOGIN_FAILURE_WINDOW_SECONDS // 60, 1)
            raise TooManyAttempts(f"Too many failed sign-ins. Try again in {minutes} minutes.")

    def record_failure(self) -> None:
        redis_client.count_in_window(self.key, settings.LOGIN_FAILURE_WINDOW_SECONDS)

    def reset(self) -> None:
        redis_client.clear_counter(self.key)
