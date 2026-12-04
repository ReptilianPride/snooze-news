from __future__ import annotations

from datetime import UTC, datetime

import pytest
import responses

from sector_ingest.clients.market import YAHOO_CHART_URL, _parse_history, fetch_sector
from sector_ingest.timeutil import unix_to_iso


def test_iso_from_unix_seconds_and_milliseconds() -> None:
    expected = datetime.fromtimestamp(1720000000, tz=UTC).isoformat().replace("+00:00", "Z")
    assert unix_to_iso(1720000000) == expected
    assert unix_to_iso(1720000000000) == expected
    assert unix_to_iso(None) is None


def test_parse_history_filters_missing_closes_and_sorts() -> None:
    result = {
        "timestamp": [1720086400, 1720000000, 1720172800],
        "indicators": {"quote": [{"close": [101.5, 100.0, None]}]},
    }

    history = _parse_history(result)
    assert [bar["close"] for bar in history] == [100.0, 101.5]
    assert history[0]["date"] < history[1]["date"]


def _chart_payload(closes: list[float]) -> dict:
    return {
        "chart": {
            "result": [
                {
                    "timestamp": [1720000000, 1720086400, 1720172800][: len(closes)],
                    "indicators": {"quote": [{"close": closes}]},
                    "meta": {"regularMarketTime": 1720172800},
                }
            ]
        }
    }


@responses.activate
def test_fetch_sector_returns_snapshot(monkeypatch) -> None:
    monkeypatch.setattr("sector_ingest.clients.http.time.sleep", lambda _: None)
    responses.add(
        responses.GET,
        YAHOO_CHART_URL.format(symbol="XLI"),
        status=200,
        json=_chart_payload([100.0, 101.0, 102.0]),
    )

    snapshot = fetch_sector("XLI", "Industrials")

    assert snapshot["symbol"] == "XLI"
    assert snapshot["price"] == 102.0
    assert snapshot["previousClose"] == 101.0
    assert snapshot["changePercent"] == pytest.approx((102.0 - 101.0) / 101.0 * 100)
    assert snapshot["asOf"] is not None
    assert "error" not in snapshot


@responses.activate
def test_fetch_sector_returns_error_snapshot_on_http_failure(monkeypatch) -> None:
    monkeypatch.setattr("sector_ingest.clients.http.time.sleep", lambda _: None)
    for _ in range(4):
        responses.add(
            responses.GET,
            YAHOO_CHART_URL.format(symbol="XLI"),
            status=500,
            body="down",
        )

    snapshot = fetch_sector("XLI", "Industrials")

    assert snapshot["price"] is None
    assert snapshot["anomaly"] is None
    assert "Yahoo chart request failed" in snapshot["error"]


@responses.activate
def test_fetch_sector_returns_error_when_no_result() -> None:
    responses.add(
        responses.GET,
        YAHOO_CHART_URL.format(symbol="XLI"),
        status=200,
        json={"chart": {"result": [], "error": {"description": "Not found"}}},
    )

    snapshot = fetch_sector("XLI", "Industrials")

    assert snapshot["error"] == "Not found"


@responses.activate
def test_fetch_sector_returns_error_for_short_history() -> None:
    responses.add(
        responses.GET,
        YAHOO_CHART_URL.format(symbol="XLI"),
        status=200,
        json=_chart_payload([100.0]),
    )

    snapshot = fetch_sector("XLI", "Industrials")

    assert snapshot["error"] == "Not enough history returned"
