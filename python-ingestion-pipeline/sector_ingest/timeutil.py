"""Timestamp conversion helpers shared by clients and storage."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from dateutil import parser as date_parser

NEWSDATA_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


def iso_z(value: datetime) -> str:
    """Return a UTC ISO-8601 string using the ``Z`` suffix."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def now_iso() -> str:
    """Return the current UTC time as an ISO-8601 ``Z`` string."""
    return iso_z(datetime.now(UTC))


def unix_to_iso(value: object) -> str | None:
    """Convert Unix seconds or milliseconds to an ISO-8601 ``Z`` string."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None

    seconds = float(value)
    if seconds > 1e12:
        seconds /= 1000.0

    try:
        return iso_z(datetime.fromtimestamp(seconds, tz=UTC))
    except (OverflowError, OSError, ValueError):
        return None


def parse_to_iso(raw: str | None) -> str | None:
    """Parse a news timestamp into an ISO-8601 ``Z`` string.

    Newsdata.io emits ``YYYY-MM-DD HH:MM:SS`` without a timezone, which is
    treated as UTC. Other formats are delegated to dateutil.
    """
    if not raw:
        return None

    if NEWSDATA_TIMESTAMP.match(raw):
        try:
            parsed = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
        except ValueError:
            return None
        return iso_z(parsed)

    try:
        parsed = date_parser.parse(raw)
    except (ValueError, TypeError, OverflowError):
        return None

    return iso_z(parsed)
