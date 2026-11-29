from __future__ import annotations

import json
from typing import Any

from sector_ingest.graph import build_investigation_graph
from sector_ingest.result import run_investigation
from sector_ingest.types import NewsResult


ARTICLES: list[NewsResult] = [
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
            "stories": [
                {"url": "https://example.com/a", "summary": "Tariffs were announced."}
            ],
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
    def __init__(self, *, fail: bool = False, articles: list[NewsResult] | None = None):
        self.fail = fail
        self.articles = articles if articles is not None else ARTICLES

    def search_many(self, queries: list[str]):
        if self.fail:
            errors = [RuntimeError("news failed") for _ in queries]
            return [None] * len(queries), errors
        return [list(self.articles) for _ in queries], [None] * len(queries)


def test_successful_investigation() -> None:
    graph = build_investigation_graph(FakeLLM(), FakeNews())
    result = run_investigation(graph, ITEM)

    assert result["outcome"] == "stories"
    assert result["status"] == "explanation_generated"
    assert result["headline"] == "Tariff news hits industrials"
    assert len(result["stories"]) == 1


def test_no_evidence_returns_no_relevant_news() -> None:
    graph = build_investigation_graph(FakeLLM(evidence=[]), FakeNews())
    result = run_investigation(graph, ITEM)

    assert result["outcome"] == "no_relevant_news"
    assert result["status"] == "no_relevant_evidence"
    assert result["stories"] == []


def test_all_news_failures_return_news_api_failed() -> None:
    graph = build_investigation_graph(FakeLLM(), FakeNews(fail=True))
    result = run_investigation(graph, ITEM)

    assert result["outcome"] == "news_api_failed"
    assert result["status"] == "news_search_failed"


def test_plan_failure_returns_llm_failed() -> None:
    graph = build_investigation_graph(FakeLLM(fail_plan=True), FakeNews())
    result = run_investigation(graph, ITEM)

    assert result["outcome"] == "llm_failed"
    assert result["status"] == "plan_failed"
