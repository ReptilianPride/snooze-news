"""Supabase persistence gateway for ingestion runs and sector briefings."""

from __future__ import annotations

from typing import Any

from supabase import create_client

from ..config import Settings
from ..domain.constants import SUCCESS_OUTCOMES
from ..domain.models import SectorResult
from ..timeutil import now_iso
from .mapping import build_news_rows, plan_news_changes


def _first_row(response: Any) -> dict[str, Any] | None:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else None
    if isinstance(data, dict):
        return data
    return None


class SupabaseStore:
    """Persist ingestion runs and sector briefings in Supabase."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: Any | None = None,
    ) -> None:
        if client is None:
            if settings is None:
                raise ValueError("SupabaseStore requires settings or a client")
            client = create_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
            )
        self.client = client

    def create_run(self, model: str | None = None) -> str | None:
        """Create an ingestion run row and return its id."""
        payload = {"model": model} if model is not None else {}
        response = (
            self.client.table("ingestion_runs").insert(payload, default_to_null=False).execute()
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
        """Finalise an ingestion run with aggregate counts."""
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
        """Persist a sector result and reconcile its news rows."""
        failed = result["outcome"] not in SUCCESS_OUTCOMES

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
            self.client.table("sector_news").select("url").eq("symbol", result["symbol"]).execute()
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
