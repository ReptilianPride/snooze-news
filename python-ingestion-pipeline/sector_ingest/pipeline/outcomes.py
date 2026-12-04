"""Map investigation state to the persisted sector result contract."""

from __future__ import annotations

import logging
from typing import Any, cast

from ..domain.constants import (
    LLM_FAILURE_STATUSES,
    OUTCOME_LLM_FAILED,
    OUTCOME_NEWS_API_FAILED,
    OUTCOME_NO_RELEVANT_NEWS,
    OUTCOME_STORIES,
    OUTCOME_UNEXPECTED_ERROR,
    STATUS_CRASHED,
    STATUS_EXPLANATION_GENERATED,
    STATUS_NEWS_SEARCH_FAILED,
    STATUS_NO_RELEVANT_EVIDENCE,
)
from ..domain.models import InvestigationInput, SectorResult
from ..protocols import GraphInvoker
from .state import AgentState, initial_state

logger = logging.getLogger(__name__)


def _empty_fields() -> dict[str, Any]:
    """Return the empty headline/summary/stories fields shared by failures."""
    return {"headline": "", "summary": "", "stories": []}


def to_sector_result(
    item: InvestigationInput,
    state: AgentState | None = None,
    error: object | None = None,
) -> SectorResult:
    """Translate graph state, or a crash, into a persistable result."""
    base = {
        "symbol": item["symbol"],
        "sector": item["sector"],
        "status": state.get("investigationStatus", STATUS_CRASHED) if state else STATUS_CRASHED,
    }

    if state is None:
        message = str(error) if error is not None else "unknown error"
        return cast(
            SectorResult,
            {
                **base,
                **_empty_fields(),
                "outcome": OUTCOME_UNEXPECTED_ERROR,
                "message": f"Unexpected error: {message}",
            },
        )

    status = state.get("investigationStatus")
    final = state.get("finalExplanation")
    stories = (final.get("stories") if final else None) or []

    if status == STATUS_EXPLANATION_GENERATED and final and len(stories) > 0:
        return cast(
            SectorResult,
            {
                **base,
                "outcome": OUTCOME_STORIES,
                "message": "",
                "headline": final["headline"],
                "summary": final["summary"],
                "stories": final["stories"],
            },
        )

    if status == STATUS_NO_RELEVANT_EVIDENCE:
        text = "No strongly relevant sector news was found in the available search results."
        return cast(
            SectorResult,
            {
                **base,
                **_empty_fields(),
                "outcome": OUTCOME_NO_RELEVANT_NEWS,
                "headline": f"No major {item['sector']} news found",
                "summary": text,
                "message": text,
            },
        )

    if status == STATUS_NEWS_SEARCH_FAILED:
        return cast(
            SectorResult,
            {
                **base,
                **_empty_fields(),
                "outcome": OUTCOME_NEWS_API_FAILED,
                "message": "The news search failed.",
            },
        )

    if status in LLM_FAILURE_STATUSES:
        return cast(
            SectorResult,
            {
                **base,
                **_empty_fields(),
                "outcome": OUTCOME_LLM_FAILED,
                "message": f"The briefing could not be generated ({status}).",
            },
        )

    return cast(
        SectorResult,
        {
            **base,
            **_empty_fields(),
            "outcome": OUTCOME_UNEXPECTED_ERROR,
            "message": f'Unexpected status "{status}".',
        },
    )


def run_investigation(graph: GraphInvoker, item: InvestigationInput) -> SectorResult:
    """Invoke the graph, converting unexpected crashes into a result."""
    try:
        state = cast(AgentState, graph.invoke(initial_state(item)))
        return to_sector_result(item, state)
    except Exception as exc:  # noqa: BLE001 - mirrors graph crash handling
        logger.warning("[%s] graph crashed: %s", item["symbol"], exc, exc_info=True)
        return to_sector_result(item, None, exc)
