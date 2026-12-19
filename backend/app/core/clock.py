"""Time handling. MySQL DATETIME has no zone, so everything stored is naive UTC."""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer


def to_naive_utc(value: datetime | None) -> datetime | None:
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


# For response fields. Without the zone, browsers read the value as their own local time.
UtcDatetime = Annotated[datetime, PlainSerializer(_as_utc, when_used="json")]
