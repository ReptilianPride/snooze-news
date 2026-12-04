from __future__ import annotations

from sector_ingest.domain.constants import (
    STATUS_EXPLANATION_FAILED,
    STATUS_EXPLANATION_GENERATED,
    STATUS_NEWS_SEARCH_FAILED,
    STATUS_NO_RELEVANT_EVIDENCE,
)
from sector_ingest.pipeline.outcomes import run_investigation, to_sector_result
from sector_ingest.pipeline.state import initial_state
from tests.fakes import ITEM, FakeGraph


def _state_with_status(status: str, **extra: object) -> dict:
    state = dict(initial_state(ITEM))
    state["investigationStatus"] = status
    state.update(extra)
    return state


def test_stories_outcome() -> None:
    state = _state_with_status(
        STATUS_EXPLANATION_GENERATED,
        finalExplanation={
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
        },
    )

    result = to_sector_result(ITEM, state)

    assert result["outcome"] == "stories"
    assert result["headline"] == "Headline"
    assert len(result["stories"]) == 1


def test_no_relevant_news_outcome() -> None:
    result = to_sector_result(ITEM, _state_with_status(STATUS_NO_RELEVANT_EVIDENCE))

    assert result["outcome"] == "no_relevant_news"
    assert result["headline"] == "No major Industrials news found"


def test_news_failure_outcome() -> None:
    result = to_sector_result(ITEM, _state_with_status(STATUS_NEWS_SEARCH_FAILED))

    assert result["outcome"] == "news_api_failed"


def test_llm_failure_outcome() -> None:
    result = to_sector_result(ITEM, _state_with_status(STATUS_EXPLANATION_FAILED))

    assert result["outcome"] == "llm_failed"
    assert "explanation_failed" in result["message"]


def test_unexpected_status_outcome() -> None:
    result = to_sector_result(ITEM, _state_with_status("mystery"))

    assert result["outcome"] == "unexpected_error"
    assert 'Unexpected status "mystery"' in result["message"]


def test_crash_outcome() -> None:
    result = to_sector_result(ITEM, None, RuntimeError("boom"))

    assert result["outcome"] == "unexpected_error"
    assert result["status"] == "crashed"
    assert "boom" in result["message"]


def test_run_investigation_wraps_graph_crash() -> None:
    result = run_investigation(FakeGraph(error=RuntimeError("boom")), ITEM)

    assert result["outcome"] == "unexpected_error"
    assert "boom" in result["message"]


def test_generated_explanation_without_stories_is_unexpected_error() -> None:
    state = _state_with_status(
        STATUS_EXPLANATION_GENERATED,
        finalExplanation={"headline": "Headline", "summary": "Summary"},
    )

    result = to_sector_result(ITEM, state)

    assert result["outcome"] == "unexpected_error"
    assert 'Unexpected status "explanation_generated"' in result["message"]
