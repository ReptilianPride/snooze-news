from __future__ import annotations

from sector_ingest.pipeline.graph import build_investigation_graph
from sector_ingest.pipeline.outcomes import run_investigation
from tests.fakes import ITEM, FakeLLM, FakeNews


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
