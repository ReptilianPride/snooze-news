from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser
from supabase import create_client

from .config import Settings
from .types import SectorResult

NEWSDATA_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _iso_z(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def to_iso(raw: str | None) -> str | None:
    if not raw:
        return None

    if NEWSDATA_TIMESTAMP.match(raw):
        parsed = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=timezone.utc
        )
        return _iso_z(parsed)

    try:
        parsed = date_parser.parse(raw)
    except (ValueError, TypeError, OverflowError):
        return None

    return _iso_z(parsed)


def build_news_rows(result: SectorResult) -> list[dict[str, Any]]:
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
    keep = {row["url"] for row in rows}
    stale = sorted(existing_urls - keep)
    updated = sum(1 for row in rows if row["url"] in existing_urls)
    inserted = len(rows) - updated
    return stale, inserted, updated


def _first_row(response: Any) -> dict[str, Any] | None:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else None
    if isinstance(data, dict):
        return data
    return None


class SupabaseStore:
    def __init__(self, settings: Settings) -> None:
        self.client = create_client(
            settings.supabase_url,
            settings.supabase_service_role_key,
        )

    def create_run(self) -> str | None:
        response = (
            self.client.table("ingestion_runs")
            .insert({}, default_to_null=False)
            .execute()
        )
        row = _first_row(response)
        return str(row["id"]) if row and row.get("id") is not None else None

    def finish_run(
        self,
        run_id: str | None,
        *,
        sectors_processed: int,
        articles_inserted: int,
        articles_updated: int,
        failed_sectors: list[dict[str, str]],
    ) -> None:
        if not run_id:
            return
        (
            self.client.table("ingestion_runs")
            .update(
                {
                    "finished_at": now_iso(),
                    "sectors_processed": sectors_processed,
                    "articles_inserted": articles_inserted,
                    "articles_updated": articles_updated,
                    "failed_sectors": failed_sectors,
                }
            )
            .eq("id", run_id)
            .execute()
        )

    def save_result(self, result: SectorResult) -> dict[str, int]:
        failed = result["outcome"] not in ("stories", "no_relevant_news")

        if failed:
            (
                self.client.table("sector_briefings")
                .upsert(
                    {
                        "symbol": result["symbol"],
                        "sector": result["sector"],
                        "last_run_status": result["outcome"],
                        "last_error": result["message"],
                    },
                    on_conflict="symbol",
                    default_to_null=False,
                )
                .execute()
            )
            return {"inserted": 0, "updated": 0}

        current_time = now_iso()
        (
            self.client.table("sector_briefings")
            .upsert(
                {
                    "symbol": result["symbol"],
                    "sector": result["sector"],
                    "outcome": result["outcome"],
                    "headline": result["headline"],
                    "summary": result["summary"],
                    "generated_at": current_time,
                    "last_success_at": current_time,
                    "last_run_status": result["outcome"],
                    "last_error": None,
                },
                on_conflict="symbol",
                default_to_null=False,
            )
            .execute()
        )

        existing_response = (
            self.client.table("sector_news")
            .select("url")
            .eq("symbol", result["symbol"])
            .execute()
        )
        existing_rows = getattr(existing_response, "data", None) or []
        existing_urls = {
            row["url"]
            for row in existing_rows
            if isinstance(row, dict) and isinstance(row.get("url"), str)
        }

        rows = build_news_rows(result)

        if rows:
            (
                self.client.table("sector_news")
                .upsert(
                    rows,
                    on_conflict="symbol,url",
                    default_to_null=False,
                )
                .execute()
            )

        stale, inserted, updated = plan_news_changes(rows, existing_urls)

        if stale:
            (
                self.client.table("sector_news")
                .delete()
                .eq("symbol", result["symbol"])
                .in_("url", stale)
                .execute()
            )

        return {"inserted": inserted, "updated": updated}
