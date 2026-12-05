from __future__ import annotations

from typing import Any

from sector_ingest.config import Settings
from sector_ingest.domain.models import SectorSnapshot
from sector_ingest.pipeline import runner
from sector_ingest.pipeline.state import initial_state
from tests.fakes import ITEM, FakeGraph, FakeStore


def _settings() -> Settings:
    return Settings(
        opencode_base_url="http://localhost:4096",
        opencode_provider_id="opencode",
        opencode_model_id="model",
        newsdata_api_key="news-key",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-key",
        number_of_queries=2,
    )


def _sector(symbol: str = "XLI", name: str = "Industrials") -> SectorSnapshot:
    return {
        "symbol": symbol,
        "name": name,
        "price": 100.0,
        "previousClose": 99.0,
        "changePercent": 1.4,
        "weekAgoClose": 98.0,
        "weeklyChangePercent": 2.0,
        "asOf": "2026-10-09T20:00:00Z",
        "history": [
            {"date": "2026-10-08", "close": 99.0},
            {"date": "2026-10-09", "close": 100.0},
        ],
        "anomaly": {
            "currentReturn": 0.01,
            "baselineMean": 0.0,
            "baselineStd": 0.005,
            "zScore": 2.1,
            "isAnomaly": True,
        },
    }


def _successful_state() -> dict[str, Any]:
    state = dict(initial_state(ITEM))
    state["investigationStatus"] = "explanation_generated"
    state["finalExplanation"] = {
        "headline": "Headline",
        "summary": "Summary",
        "stories": [
            {
                "title": "Title",
                "url": "https://example.com/a",
                "source": "Source",
                "publishedAt": "2026-10-09 13:21:35",
                "summary": "Story",
            }
        ],
    }
    return state


def _patch_pipeline(monkeypatch, sectors, graph) -> None:
    monkeypatch.setattr(runner, "fetch_all_sectors", lambda: sectors)
    monkeypatch.setattr(runner, "_build_graph", lambda settings: graph)


def test_dry_run_success_reports_without_saving(monkeypatch, capsys) -> None:
    _patch_pipeline(monkeypatch, [_sector()], FakeGraph(state=_successful_state()))

    exit_code = runner.run_ingest(_settings(), dry_run=True, sleep_seconds=0)

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "stories: +0 new, 0 updated" in output
    assert "dry-run headline: Headline" in output
    assert "'sectorsProcessed': 1" in output


def test_successful_run_uses_store(monkeypatch) -> None:
    store = FakeStore()
    _patch_pipeline(monkeypatch, [_sector()], FakeGraph(state=_successful_state()))
    monkeypatch.setattr(runner, "SupabaseStore", lambda settings: store)

    exit_code = runner.run_ingest(_settings(), sleep_seconds=0)

    assert exit_code == 0
    assert store.created == 1
    assert store.created_models == ["opencode/model"]
    assert len(store.saved) == 1
    assert store.finished[0]["sectors_processed"] == 1
    assert store.finished[0]["articles_inserted"] == 1


def test_invalid_market_data_is_skipped(monkeypatch, capsys) -> None:
    sector = _sector()
    sector["anomaly"] = None
    _patch_pipeline(monkeypatch, [sector], FakeGraph(state=_successful_state()))

    exit_code = runner.run_ingest(_settings(), dry_run=True, sleep_seconds=0)

    assert exit_code == 1
    assert "skipped: missing market data" in capsys.readouterr().out


def test_failed_outcome_marks_run_failed(monkeypatch) -> None:
    state = dict(initial_state(ITEM))
    state["investigationStatus"] = "news_search_failed"
    _patch_pipeline(monkeypatch, [_sector()], FakeGraph(state=state))

    exit_code = runner.run_ingest(_settings(), dry_run=True, sleep_seconds=0)

    assert exit_code == 1


def test_missing_only_sector_fails_run(monkeypatch) -> None:
    _patch_pipeline(monkeypatch, [_sector()], FakeGraph(state=_successful_state()))

    exit_code = runner.run_ingest(_settings(), only="XLK", dry_run=True, sleep_seconds=0)

    assert exit_code == 1


def test_store_failure_is_recorded(monkeypatch) -> None:
    class FailingStore(FakeStore):
        def save_result(self, result):
            raise RuntimeError("db down")

    _patch_pipeline(monkeypatch, [_sector()], FakeGraph(state=_successful_state()))
    monkeypatch.setattr(runner, "SupabaseStore", lambda settings: FailingStore())

    exit_code = runner.run_ingest(_settings(), sleep_seconds=0)

    assert exit_code == 1


def test_skipped_sector_does_not_sleep(monkeypatch) -> None:
    sector = _sector()
    sector["anomaly"] = None
    sleeps: list[float] = []
    monkeypatch.setattr(runner.time, "sleep", sleeps.append)
    _patch_pipeline(monkeypatch, [sector], FakeGraph(state=_successful_state()))

    runner.run_ingest(_settings(), dry_run=True, sleep_seconds=1.0)

    assert sleeps == []


def test_processed_sector_sleeps_between_requests(monkeypatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(runner.time, "sleep", sleeps.append)
    _patch_pipeline(monkeypatch, [_sector()], FakeGraph(state=_successful_state()))

    runner.run_ingest(_settings(), dry_run=True, sleep_seconds=0.5)

    assert sleeps == [0.5]


def test_finish_run_failure_does_not_mask_summary(monkeypatch, capsys) -> None:
    class FailingStore(FakeStore):
        def finish_run(self, run_id, **kwargs):
            raise RuntimeError("finish down")

    _patch_pipeline(monkeypatch, [_sector()], FakeGraph(state=_successful_state()))
    monkeypatch.setattr(runner, "SupabaseStore", lambda settings: FailingStore())

    exit_code = runner.run_ingest(_settings(), sleep_seconds=0)

    assert exit_code == 0
    assert "Failed to finalise ingestion run: finish down" in capsys.readouterr().out
