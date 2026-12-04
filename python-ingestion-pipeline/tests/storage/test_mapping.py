from __future__ import annotations

from sector_ingest.domain.models import SectorResult
from sector_ingest.storage.mapping import build_news_rows, plan_news_changes, to_iso


def _result() -> SectorResult:
    return {
        "symbol": "XLI",
        "sector": "Industrials",
        "outcome": "stories",
        "status": "explanation_generated",
        "message": "",
        "headline": "Headline",
        "summary": "Summary",
        "stories": [
            {
                "title": "Title",
                "url": "https://example.com/a",
                "source": "Source",
                "publishedAt": "2026-10-09 13:21:35",
                "summary": "Story summary",
            }
        ],
    }


def test_to_iso_handles_newsdata_timestamp() -> None:
    assert to_iso("2026-10-09 13:21:35") == "2026-10-09T13:21:35Z"
    assert to_iso("2026-10-09T13:21:35Z") == "2026-10-09T13:21:35Z"


def test_to_iso_handles_invalid_timestamp() -> None:
    assert to_iso("not a date") is None
    assert to_iso(None) is None


def test_build_news_rows_converts_published_at() -> None:
    rows = build_news_rows(_result())
    assert rows == [
        {
            "symbol": "XLI",
            "title": "Title",
            "summary": "Story summary",
            "url": "https://example.com/a",
            "source": "Source",
            "published_at": "2026-10-09T13:21:35Z",
        }
    ]


def test_plan_news_changes() -> None:
    rows = build_news_rows(_result())
    stale, inserted, updated = plan_news_changes(
        rows, {"https://example.com/a", "https://example.com/old"}
    )

    assert stale == ["https://example.com/old"]
    assert inserted == 0
    assert updated == 1


def test_plan_news_changes_inserts_new_rows() -> None:
    rows = build_news_rows(_result())
    stale, inserted, updated = plan_news_changes(rows, {"https://example.com/old"})

    assert stale == ["https://example.com/old"]
    assert inserted == 1
    assert updated == 0
