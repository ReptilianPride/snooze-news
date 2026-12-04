"""Pure mapping between pipeline results and database rows."""

from __future__ import annotations

from typing import Any

from ..domain.models import SectorResult
from ..timeutil import parse_to_iso


def to_iso(raw: str | None) -> str | None:
    """Normalise a news timestamp to an ISO-8601 ``Z`` string."""
    return parse_to_iso(raw)


def build_news_rows(result: SectorResult) -> list[dict[str, Any]]:
    """Build ``sector_news`` rows from a successful sector result."""
    return [
        {
            "symbol": result["symbol"],
            "title": story["title"],
            "summary": story["summary"],
            "url": story["url"],
            "source": story["source"],
            "published_at": to_iso(story["publishedAt"]),
        }
        for story in result["stories"]
    ]


def plan_news_changes(
    rows: list[dict[str, Any]], existing_urls: set[str]
) -> tuple[list[str], int, int]:
    """Return stale URLs, inserted count, and updated count."""
    keep = {row["url"] for row in rows}
    stale = sorted(existing_urls - keep)
    updated = sum(1 for row in rows if row["url"] in existing_urls)
    inserted = len(rows) - updated
    return stale, inserted, updated
