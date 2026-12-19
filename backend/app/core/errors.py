"""Business-rule failures and the HTTP status each one maps to.

They extend ValueError, so a message is always safe to show to the caller. Any other
exception is treated as a fault: logged in full, reported to the client only by id.
"""


class DomainError(ValueError):
    status_code = 400


class ForbiddenError(DomainError):
    """The caller is known but may not act on this record."""

    status_code = 403


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    """The record is no longer in a state that allows this action."""

    status_code = 409
