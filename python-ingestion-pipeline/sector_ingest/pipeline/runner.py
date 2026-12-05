"""Orchestration for a full sector-ingestion run."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..clients.llm import LLMClient
from ..clients.market import fetch_all_sectors
from ..clients.news import NewsDataClient
from ..config import Settings
from ..domain.constants import SUCCESS_OUTCOMES
from ..domain.models import InvestigationInput, SectorSnapshot
from ..protocols import GraphInvoker, ResultStore
from ..storage.supabase import SupabaseStore
from .graph import build_investigation_graph
from .outcomes import run_investigation

DEFAULT_SLEEP_SECONDS = 1.5


def _format_duration(seconds: float) -> str:
    whole = int(seconds)
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{seconds:.1f}s"


@dataclass
class _RunState:
    """Mutable counters and failures accumulated during one run."""

    processed: int = 0
    inserted: int = 0
    updated: int = 0
    failed_sectors: list[dict[str, str]] = field(default_factory=list)

    def record_failure(self, symbol: str, reason: str) -> None:
        self.failed_sectors.append({"symbol": symbol, "reason": reason})


def _model_name(settings: Settings) -> str:
    """Return the provider/model identifier recorded for each run."""
    return f"{settings.opencode_provider_id}/{settings.opencode_model_id}"


def _build_graph(settings: Settings) -> GraphInvoker:
    llm = LLMClient(settings)
    news_client = NewsDataClient(settings.newsdata_api_key)
    return build_investigation_graph(llm, news_client, settings.number_of_queries)


def _select_sectors(only: str | None) -> list[SectorSnapshot]:
    sectors = fetch_all_sectors()
    if only:
        sectors = [sector for sector in sectors if sector["symbol"] == only]
    if not sectors:
        raise RuntimeError(f"No matching sector: {only}")
    return sectors


def _to_investigation_input(
    sector: SectorSnapshot,
) -> tuple[InvestigationInput | None, str | None]:
    """Validate market data and convert it to the graph input contract."""
    change_percent = sector.get("changePercent")
    anomaly = sector.get("anomaly")
    if (
        sector.get("error")
        or anomaly is None
        or not isinstance(change_percent, (int, float))
        or isinstance(change_percent, bool)
    ):
        return None, sector.get("error") or "missing market data"

    item: InvestigationInput = {
        "symbol": sector["symbol"],
        "sector": sector["name"],
        "zScore": float(anomaly["zScore"]),
        "changePercent": float(change_percent),
    }
    return item, None


def _process_sector(
    sector: SectorSnapshot,
    graph: GraphInvoker,
    store: ResultStore | None,
    dry_run: bool,
    state: _RunState,
) -> bool:
    """Process one sector; return ``False`` when it was skipped."""
    symbol = sector["symbol"]
    print(f"\n>>> {symbol} ({sector['name']})")

    item, reason = _to_investigation_input(sector)
    if item is None:
        state.record_failure(symbol, reason or "missing market data")
        print(f"    skipped: {reason}")
        return False

    try:
        result = run_investigation(graph, item)

        counts = store.save_result(result) if store is not None else {"inserted": 0, "updated": 0}

        state.inserted += counts["inserted"]
        state.updated += counts["updated"]
        state.processed += 1

        print(f"    {result['outcome']}: +{counts['inserted']} new, {counts['updated']} updated")

        if dry_run:
            print(f"    dry-run headline: {result['headline'] or '(none)'}")
            print(f"    dry-run stories: {len(result['stories'])}")

        if result["outcome"] not in SUCCESS_OUTCOMES:
            state.record_failure(symbol, result["outcome"])
    except Exception as exc:  # noqa: BLE001 - keep processing other sectors
        print(f"    save failed: {exc}")
        state.record_failure(symbol, str(exc) or "save failed")

    return True


def _finish_run(store: ResultStore | None, run_id: str | None, state: _RunState) -> None:
    if store is None or run_id is None:
        return
    try:
        store.finish_run(
            run_id,
            sectors_processed=state.processed,
            articles_inserted=state.inserted,
            articles_updated=state.updated,
            failed_sectors=state.failed_sectors,
        )
    except Exception as exc:  # noqa: BLE001 - never hide the main result
        print(f"Failed to finalise ingestion run: {exc}")


def _print_summary(state: _RunState, elapsed: float) -> None:
    print("\n=== SUMMARY ===")
    print(
        {
            "sectorsProcessed": state.processed,
            "articlesInserted": state.inserted,
            "articlesUpdated": state.updated,
            "failedSectors": state.failed_sectors,
            "elapsedSeconds": round(elapsed, 2),
            "elapsed": _format_duration(elapsed),
        }
    )


def run_ingest(
    settings: Settings,
    *,
    only: str | None = None,
    dry_run: bool = False,
    sleep_seconds: float = DEFAULT_SLEEP_SECONDS,
) -> int:
    """Run the full ingestion workflow and return a process exit code."""
    start = time.perf_counter()
    state = _RunState()
    store: ResultStore | None = None
    run_id: str | None = None

    try:
        if not dry_run:
            store = SupabaseStore(settings)
            run_id = store.create_run(_model_name(settings))

        graph = _build_graph(settings)
        sectors = _select_sectors(only)

        for sector in sectors:
            if _process_sector(sector, graph, store, dry_run, state):
                time.sleep(max(sleep_seconds, 0))

    except Exception as exc:  # noqa: BLE001 - finalise the run before exiting
        print(f"Ingestion crashed: {exc}")
        state.record_failure(only or "RUN", str(exc) or "ingestion crashed")

    finally:
        _finish_run(store, run_id, state)

    elapsed = time.perf_counter() - start
    _print_summary(state, elapsed)

    return 0 if not state.failed_sectors else 1
