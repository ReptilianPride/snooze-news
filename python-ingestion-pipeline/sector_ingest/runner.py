from __future__ import annotations

import time

from .config import Settings
from .graph import build_investigation_graph
from .llm import LLMClient
from .market import fetch_all_sectors
from .news import NewsDataClient
from .result import run_investigation
from .save import SupabaseStore

DEFAULT_SLEEP_SECONDS = 1.5
SUCCESS_OUTCOMES = {"stories", "no_relevant_news"}

def _format_duration(seconds: float) -> str:
    whole = int(seconds)
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{seconds:.1f}s"


def _failure(symbol: str, reason: str) -> dict[str, str]:
    return {"symbol": symbol, "reason": reason}


def run_ingest(
    settings: Settings,
    *,
    only: str | None = None,
    dry_run: bool = False,
    sleep_seconds: float = DEFAULT_SLEEP_SECONDS,
) -> int:
    start = time.perf_counter()
    processed = 0
    inserted = 0
    updated = 0
    failed_sectors: list[dict[str, str]] = []
    run_id: str | None = None
    store: SupabaseStore | None = None

    try:
        if not dry_run:
            store = SupabaseStore(settings)
            run_id = store.create_run()

        llm = LLMClient(settings)
        news_client = NewsDataClient(settings.newsdata_api_key)
        graph = build_investigation_graph(llm, news_client, settings.number_of_queries)

        sectors = fetch_all_sectors()
        if only:
            sectors = [sector for sector in sectors if sector["symbol"] == only]

        if not sectors:
            raise RuntimeError(f"No matching sector: {only}")

        for sector in sectors:
            symbol = sector["symbol"]
            print(f"\n>>> {symbol} ({sector['name']})")

            change_percent = sector.get("changePercent")
            if (
                sector.get("error")
                or sector.get("anomaly") is None
                or not isinstance(change_percent, (int, float))
                or isinstance(change_percent, bool)
            ):
                reason = sector.get("error") or "missing market data"
                failed_sectors.append(_failure(symbol, reason))
                print(f"    skipped: {reason}")
                continue

            item = {
                "symbol": symbol,
                "sector": sector["name"],
                "zScore": float(sector["anomaly"]["zScore"]),
                "changePercent": float(change_percent),
            }

            try:
                result = run_investigation(graph, item)

                if store is not None:
                    counts = store.save_result(result)
                else:
                    counts = {"inserted": 0, "updated": 0}

                inserted += counts["inserted"]
                updated += counts["updated"]
                processed += 1

                print(
                    f"    {result['outcome']}: "
                    f"+{counts['inserted']} new, {counts['updated']} updated"
                )

                if dry_run:
                    print(f"    dry-run headline: {result['headline'] or '(none)'}")
                    print(f"    dry-run stories: {len(result['stories'])}")

                if result["outcome"] not in SUCCESS_OUTCOMES:
                    failed_sectors.append(_failure(symbol, result["outcome"]))
            except Exception as exc:  # noqa: BLE001 - keep processing other sectors
                print(f"    save failed: {exc}")
                failed_sectors.append(_failure(symbol, str(exc) or "save failed"))

            time.sleep(max(sleep_seconds, 0))

    except Exception as exc:  # noqa: BLE001 - finalise the run before exiting
        print(f"Ingestion crashed: {exc}")
        failed_sectors.append(_failure(only or "RUN", str(exc) or "ingestion crashed"))

    finally:
        if store is not None and run_id is not None:
            try:
                store.finish_run(
                    run_id,
                    sectors_processed=processed,
                    articles_inserted=inserted,
                    articles_updated=updated,
                    failed_sectors=failed_sectors,
                )
            except Exception as exc:  # noqa: BLE001 - never hide the main result
                print(f"Failed to finalise ingestion run: {exc}")

    elapsed = time.perf_counter() - start

    print("\n=== SUMMARY ===")
    print(
        {
            "sectorsProcessed": processed,
            "articlesInserted": inserted,
            "articlesUpdated": updated,
            "failedSectors": failed_sectors,
            "elapsedSeconds": round(elapsed, 2),
            "elapsed": _format_duration(elapsed),

        }
    )

    return 0 if not failed_sectors else 1
