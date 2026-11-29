from __future__ import annotations

from typing import Any

from .agent_state import AgentState, initial_state
from .types import InvestigationInput, SectorResult

LLM_FAILURES = {"plan_failed", "evidence_validation_failed", "explanation_failed"}

EMPTY = {"headline": "", "summary": "", "stories": []}


def to_sector_result(
    item: InvestigationInput,
    state: AgentState | None = None,
    error: object | None = None,
) -> SectorResult:
    base = {
        "symbol": item["symbol"],
        "sector": item["sector"],
        "status": state.get("investigationStatus", "crashed") if state else "crashed",
    }

    if state is None:
        message = str(error) if error is not None else "unknown error"
        return {
            **base,
            **EMPTY,
            "outcome": "unexpected_error",
            "message": f"Unexpected error: {message}",
        }

    status = state.get("investigationStatus")
    final = state.get("finalExplanation")
    stories = (final or {}).get("stories") or []

    if status == "explanation_generated" and final and len(stories) > 0:
        return {
            **base,
            "outcome": "stories",
            "message": "",
            "headline": final["headline"],
            "summary": final["summary"],
            "stories": final["stories"],
        }

    if status == "no_relevant_evidence":
        text = "No strongly relevant sector news was found in the available search results."
        return {
            **base,
            **EMPTY,
            "outcome": "no_relevant_news",
            "headline": f"No major {item['sector']} news found",
            "summary": text,
            "message": text,
        }

    if status == "news_search_failed":
        return {
            **base,
            **EMPTY,
            "outcome": "news_api_failed",
            "message": "The news search failed.",
        }

    if status in LLM_FAILURES:
        return {
            **base,
            **EMPTY,
            "outcome": "llm_failed",
            "message": f"The briefing could not be generated ({status}).",
        }

    return {
        **base,
        **EMPTY,
        "outcome": "unexpected_error",
        "message": f'Unexpected status "{status}".',
    }


def run_investigation(graph: Any, item: InvestigationInput) -> SectorResult:
    try:
        state = graph.invoke(initial_state(item))
        return to_sector_result(item, state)
    except Exception as exc:  # noqa: BLE001 - mirror TS graph crash handling
        print(f"[{item['symbol']}] graph crashed: {exc}")
        return to_sector_result(item, None, exc)
