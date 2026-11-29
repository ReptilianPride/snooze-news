from __future__ import annotations

from datetime import datetime, timezone

from sector_ingest.market import _iso_from_unix, _parse_history


def test_iso_from_unix_seconds_and_milliseconds() -> None:
    expected = (
        datetime.fromtimestamp(1720000000, tz=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )
    assert _iso_from_unix(1720000000) == expected
    assert _iso_from_unix(1720000000000) == expected
    assert _iso_from_unix(None) is None


def test_parse_history_filters_missing_closes_and_sorts() -> None:
    result = {
        "timestamp": [1720086400, 1720000000, 1720172800],
        "indicators": {"quote": [{"close": [101.5, 100.0, None]}]},
    }

    history = _parse_history(result)
    assert [bar["close"] for bar in history] == [100.0, 101.5]
    assert history[0]["date"] < history[1]["date"]
