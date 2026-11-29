from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

from .anomaly import compute_anomaly
from .http import build_session, get_with_retry
from .sectors import SECTORS
from .types import DailyBar, SectorSnapshot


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

def _iso_from_unix(value: object) -> str | None:
    if not isinstance(value, (int, float)):
        return None
    seconds = float(value)
    if seconds > 1e12:
        seconds /= 1000.0
    try:
        return (
            datetime.fromtimestamp(seconds, tz=timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
    except (OverflowError, OSError, ValueError):
        return None


def _parse_history(result: dict) -> list[DailyBar]:
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    closes = quote.get("close") or []

    history: list[DailyBar] = []
    for timestamp, close in zip(timestamps, closes):
        if not isinstance(close, (int, float)) or isinstance(close, bool):
            continue
        if not math.isfinite(float(close)):
            continue
        try:
            day = datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d")
        except (OverflowError, OSError, TypeError, ValueError):
            continue
        history.append({"date": day, "close": float(close)})

    history.sort(key=lambda bar: bar["date"])
    return history

def fetch_sector(symbol: str, name: str) -> SectorSnapshot:
    try:
        now = int(time.time())
        params = {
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
            body = response.text[:500] if response.text else "<no body>"
            raise RuntimeError(
                f"Yahoo chart request failed ({response.status_code}): {body}"
            )

        payload = response.json()
        chart = payload.get("chart") or {}
        results = chart.get("result") or []
        if not results:
            error = chart.get("error") or {}
            description = error.get("description") or "No chart result returned"
            raise RuntimeError(description)

        result = results[0]
        history = _parse_history(result)

        if len(history) < 2:
            raise RuntimeError("Not enough history returned")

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
            "asOf": _iso_from_unix(meta.get("regularMarketTime")),
            "history": history,
            "anomaly": anomaly,
        }
    except (requests.RequestException, RuntimeError, ValueError, KeyError, TypeError) as exc:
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
    workers = min(len(SECTORS), 11)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        return list(
            executor.map(
                lambda sector: fetch_sector(sector["symbol"], sector["name"]),
                SECTORS,
            )
        )