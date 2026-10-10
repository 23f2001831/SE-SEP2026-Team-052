from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer


def _utc_iso(d: datetime) -> str:
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# DB stores naive UTC; always emit explicit UTC ("...Z") to clients.
UTCDatetime = Annotated[datetime, PlainSerializer(_utc_iso, return_type=str)]


def to_naive_utc(d: datetime) -> datetime:
    if d.tzinfo is not None:
        d = d.astimezone(timezone.utc).replace(tzinfo=None)
    return d
