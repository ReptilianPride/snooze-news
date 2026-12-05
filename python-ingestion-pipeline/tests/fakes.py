"""Shared test doubles for pipeline and runner tests."""

from __future__ import annotations

import json
from typing import Any

from sector_ingest.domain.models import SectorResult

ARTICLES = [
    {
        "title": "Industrial tariffs announced",
        "url": "https://example.com/a",
        "source": "Example",
        "publishedAt": "2026-10-09 13:21:35",
        "snippet": "Tariff details",
    }
]

ITEM = {
    "symbol": "XLI",
    "sector": "Industrials",
    "zScore": 2.1,
    "changePercent": 1.4,
}


class FakeLLM:
    """Deterministic LLM double that answers based on the prompt step."""

    def __init__(
        self,
        *,
        plan: list[str] | None = None,
        queries: list[str] | None = None,
        evidence: list[dict[str, Any]] | None = None,
        final: dict[str, Any] | None = None,
        fail_plan: bool = False,
    ) -> None:
        self.plan = plan or ["Check industrial news"]
        self.queries = queries or ["industrial tariffs", "manufacturing PMI"]
        self.evidence = (
            evidence
            if evidence is not None
            else [
                {
                    "url": "https://example.com/a",
                    "relevance": 0.92,
                    "sectorRelevance": True,
                    "reason": "Sector-wide policy news",
                }
            ]
        )
        self.final = final or {
            "headline": "Tariff news hits industrials",
            "summary": "Tariffs were announced. The sector is watching the impact.",
            "stories": [{"url": "https://example.com/a", "summary": "Tariffs were announced."}],
        }
        self.fail_plan = fail_plan

    def ask(self, prompt: str) -> str:
        if "Produce a short investigation plan" in prompt:
            if self.fail_plan:
                raise RuntimeError("plan failed")
            return json.dumps(self.plan)
        if "Your job: come up with" in prompt:
            return json.dumps(self.queries)
        if "Evaluate every article above" in prompt:
            return json.dumps(self.evidence)
        if "You are writing a short briefing" in prompt:
            return json.dumps(self.final)
        raise AssertionError("Unexpected prompt")


class FakeNews:
    """News client double returning the same article batch for every query."""

    def __init__(self, *, fail: bool = False, articles: list[dict[str, Any]] | None = None):
        self.fail = fail
        self.articles = articles if articles is not None else ARTICLES

    def search_many(self, queries: list[str]):
        if self.fail:
            errors = [RuntimeError("news failed") for _ in queries]
            return [None] * len(queries), errors
        return [list(self.articles) for _ in queries], [None] * len(queries)


class FakeGraph:
    """Graph double returning a canned state or raising an error."""

    def __init__(
        self, *, state: dict[str, Any] | None = None, error: Exception | None = None
    ) -> None:
        self.state = state if state is not None else {}
        self.error = error

    def invoke(self, state: dict[str, Any]) -> dict[str, Any]:
        if self.error is not None:
            raise self.error
        return self.state


class FakeStore:
    """Persistence double recording run lifecycle and saved results."""

    def __init__(self, *, counts: dict[str, int] | None = None) -> None:
        self.counts = counts or {"inserted": 1, "updated": 0}
        self.created = 0
        self.created_models: list[str | None] = []
        self.finished: list[dict[str, Any]] = []
        self.saved: list[SectorResult] = []

    def create_run(self, model: str | None = None) -> str | None:
        self.created += 1
        self.created_models.append(model)
        return "run-1"

    def finish_run(self, run_id: str | None, **kwargs: Any) -> None:
        self.finished.append({"run_id": run_id, **kwargs})

    def save_result(self, result: SectorResult) -> dict[str, int]:
        self.saved.append(result)
        return dict(self.counts)
