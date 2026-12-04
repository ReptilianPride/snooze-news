"""Client for Yahoo Finance chart data and snapshot assembly."""

from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import requests

from ..domain.anomaly import compute_anomaly
from ..domain.constants import SECTORS
from ..domain.models import DailyBar, SectorSnapshot
from ..errors import ExternalServiceError
from ..timeutil import unix_to_iso
from .http import build_session, error_body, get_with_retry

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
}


def _parse_history(result: dict) -> list[DailyBar]:
    """Extract valid daily closes from a Yahoo chart result."""
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    closes = quote.get("close") or []

    history: list[DailyBar] = []
    for timestamp, close in zip(timestamps, closes, strict=False):
        if not isinstance(close, (int, float)) or isinstance(close, bool):
            continue
        if not math.isfinite(float(close)):
            continue
        try:
            day = datetime.fromtimestamp(timestamp, tz=UTC).strftime("%Y-%m-%d")
        except (OverflowError, OSError, TypeError, ValueError):
            continue
        history.append({"date": day, "close": float(close)})

    history.sort(key=lambda bar: bar["date"])
    return history


def fetch_sector(symbol: str, name: str) -> SectorSnapshot:
    """Fetch a sector snapshot, returning an error snapshot on failure."""
    try:
        now = int(time.time())
        params: dict[str, str | int] = {
            "period1": now - 90 * 24 * 60 * 60,
            "period2": now,
            "interval": "1d",
            "includePrePost": "false",
        }

        with build_session(HEADERS) as session:
            response = get_with_retry(
                session,
                YAHOO_CHART_URL.format(symbol=symbol),
                params=params,
                timeout=30.0,
            )

        if not response.ok:
            raise ExternalServiceError(
                f"Yahoo chart request failed ({response.status_code}): {error_body(response)}",
                service="yahoo",
            )

        payload = response.json()
        chart = payload.get("chart") or {}
        results = chart.get("result") or []
        if not results:
            error = chart.get("error") or {}
            description = error.get("description") or "No chart result returned"
            raise ExternalServiceError(description, service="yahoo")

        result = results[0]
        history = _parse_history(result)

        if len(history) < 2:
            raise ExternalServiceError("Not enough history returned", service="yahoo")

        closes = [bar["close"] for bar in history]
        anomaly = compute_anomaly(closes)

        latest = history[-1]
        previous = history[-2]
        week_ago = history[-6] if len(history) >= 6 else None

        change_percent = None
        if previous["close"] != 0:
            change_percent = ((latest["close"] - previous["close"]) / previous["close"]) * 100

        weekly_change_percent = None
        if week_ago is not None and week_ago["close"] != 0:
            weekly_change_percent = (
                (latest["close"] - week_ago["close"]) / week_ago["close"]
            ) * 100

        meta = result.get("meta") or {}

        return {
            "symbol": symbol,
            "name": name,
            "price": latest["close"],
            "previousClose": previous["close"],
            "changePercent": change_percent,
            "weekAgoClose": week_ago["close"] if week_ago else None,
            "weeklyChangePercent": weekly_change_percent,
            "asOf": unix_to_iso(meta.get("regularMarketTime")),
            "history": history,
            "anomaly": anomaly,
        }
    except (
        requests.RequestException,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        return {
            "symbol": symbol,
            "name": name,
            "price": None,
            "previousClose": None,
            "changePercent": None,
            "weekAgoClose": None,
            "weeklyChangePercent": None,
            "asOf": None,
            "history": [],
            "anomaly": None,
            "error": str(exc) or "Unknown Error",
        }


def fetch_all_sectors() -> list[SectorSnapshot]:
    """Fetch all configured sectors concurrently, preserving order."""
    workers = min(len(SECTORS), 11)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        return list(
            executor.map(
                lambda sector: fetch_sector(sector["symbol"], sector["name"]),
                SECTORS,
            )
        )
