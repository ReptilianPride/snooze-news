from __future__ import annotations

from typing import Any

from sector_ingest.domain.models import SectorResult
from sector_ingest.storage.supabase import SupabaseStore


class FakeResponse:
    def __init__(self, data: list[dict[str, Any]] | None = None) -> None:
        self.data = data or []


class FakeBuilder:
    def __init__(self, client: FakeClient, table: str) -> None:
        self.client = client
        self.table = table
        self.action: str | None = None
        self.payload: Any = None
        self.filters: list[tuple[str, str, Any]] = []
        self.kwargs: dict[str, Any] = {}

    def insert(self, payload: Any, **kwargs: Any) -> FakeBuilder:
        self.action = "insert"
        self.payload = payload
        self.kwargs = kwargs
        return self

    def upsert(self, payload: Any, **kwargs: Any) -> FakeBuilder:
        self.action = "upsert"
        self.payload = payload
        self.kwargs = kwargs
        return self

    def update(self, payload: Any, **kwargs: Any) -> FakeBuilder:
        self.action = "update"
        self.payload = payload
        self.kwargs = kwargs
        return self

    def select(self, *columns: str, **kwargs: Any) -> FakeBuilder:
        self.action = "select"
        self.payload = columns
        self.kwargs = kwargs
        return self

    def delete(self, **kwargs: Any) -> FakeBuilder:
        self.action = "delete"
        self.payload = None
        self.kwargs = kwargs
        return self

    def eq(self, column: str, value: Any) -> FakeBuilder:
        self.filters.append(("eq", column, value))
        return self

    def in_(self, column: str, values: Any) -> FakeBuilder:
        self.filters.append(("in_", column, values))
        return self

    def execute(self) -> FakeResponse:
        self.client.executed.append(
            {
                "table": self.table,
                "action": self.action,
                "payload": self.payload,
                "filters": self.filters,
                "kwargs": self.kwargs,
            }
        )
        if self.action == "select":
            return FakeResponse(self.client.existing_rows)
        if self.action == "insert":
            return FakeResponse(self.client.inserted_rows)
        return FakeResponse()


class FakeClient:
    def __init__(
        self,
        *,
        existing_rows: list[dict[str, Any]] | None = None,
        inserted_rows: list[dict[str, Any]] | None = None,
    ) -> None:
        self.existing_rows = existing_rows or []
        self.inserted_rows = inserted_rows or []
        self.executed: list[dict[str, Any]] = []

    def table(self, table: str) -> FakeBuilder:
        return FakeBuilder(self, table)


def _store(client: FakeClient) -> SupabaseStore:
    return SupabaseStore(client=client)


def _result(stories: list[dict[str, Any]] | None = None) -> SectorResult:
    return {
        "symbol": "XLI",
        "sector": "Industrials",
        "outcome": "stories",
        "status": "explanation_generated",
        "message": "",
        "headline": "Headline",
        "summary": "Summary",
        "stories": stories
        if stories is not None
        else [
            {
                "title": "Title",
                "url": "https://example.com/new",
                "source": "Source",
                "publishedAt": "2026-10-09 13:21:35",
                "summary": "Story summary",
            }
        ],
    }


def test_create_run_returns_id() -> None:
    client = FakeClient(inserted_rows=[{"id": "run-1"}])
    assert _store(client).create_run("opencode/model") == "run-1"

    call = client.executed[0]
    assert call["table"] == "ingestion_runs"
    assert call["action"] == "insert"
    assert call["payload"] == {"model": "opencode/model"}
    assert call["kwargs"]["default_to_null"] is False


def test_finish_run_writes_aggregate_counts() -> None:
    client = FakeClient()
    _store(client).finish_run(
        "run-1",
        sectors_processed=2,
        articles_inserted=3,
        articles_updated=4,
        failed_sectors=[{"symbol": "XLI", "reason": "llm_failed"}],
    )

    call = client.executed[0]
    assert call["table"] == "ingestion_runs"
    assert call["action"] == "update"
    assert call["filters"] == [("eq", "id", "run-1")]
    assert call["payload"]["sectors_processed"] == 2
    assert call["payload"]["articles_inserted"] == 3
    assert call["payload"]["articles_updated"] == 4


def test_failed_result_only_updates_status_columns() -> None:
    client = FakeClient()
    result = _result()
    result["outcome"] = "llm_failed"
    result["message"] = "Briefing failed"

    counts = _store(client).save_result(result)

    assert counts == {"inserted": 0, "updated": 0}
    assert len(client.executed) == 1
    call = client.executed[0]
    assert call["table"] == "sector_briefings"
    assert call["action"] == "upsert"
    assert call["payload"] == {
        "symbol": "XLI",
        "sector": "Industrials",
        "last_run_status": "llm_failed",
        "last_error": "Briefing failed",
    }
    assert call["kwargs"]["on_conflict"] == "symbol"


def test_success_result_upserts_briefing_and_reconciles_news() -> None:
    client = FakeClient(existing_rows=[{"url": "https://example.com/old"}])
    counts = _store(client).save_result(_result())

    assert counts == {"inserted": 1, "updated": 0}
    actions = [(call["table"], call["action"]) for call in client.executed]
    assert actions == [
        ("sector_briefings", "upsert"),
        ("sector_news", "select"),
        ("sector_news", "upsert"),
        ("sector_news", "delete"),
    ]

    news_upsert = client.executed[2]
    assert news_upsert["kwargs"]["on_conflict"] == "symbol,url"
    assert news_upsert["payload"][0]["published_at"] == "2026-10-09T13:21:35Z"

    delete = client.executed[3]
    assert delete["filters"] == [
        ("eq", "symbol", "XLI"),
        ("in_", "url", ["https://example.com/old"]),
    ]


def test_no_news_result_still_updates_briefing() -> None:
    client = FakeClient(existing_rows=[{"url": "https://example.com/old"}])
    result = _result(stories=[])
    result["outcome"] = "no_relevant_news"

    counts = _store(client).save_result(result)

    assert counts == {"inserted": 0, "updated": 0}
    actions = [(call["table"], call["action"]) for call in client.executed]
    assert actions == [
        ("sector_briefings", "upsert"),
        ("sector_news", "select"),
        ("sector_news", "delete"),
    ]
