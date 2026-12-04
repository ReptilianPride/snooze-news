"""LangGraph state shape for a single sector investigation."""

from __future__ import annotations

from ..domain.constants import STATUS_PENDING
from ..domain.models import (
    Evidence,
    FinalExplanation,
    InvestigationInput,
    InvestigationStatus,
    NewsResult,
)


class AgentState(InvestigationInput, total=False):
    investigationStatus: InvestigationStatus
    investigationPlan: list[str]
    news: list[NewsResult]
    evidence: list[Evidence]
    finalExplanation: FinalExplanation | None


def initial_state(item: InvestigationInput) -> AgentState:
    """Build the initial graph state for ``item``."""
    return {
        "symbol": item["symbol"],
        "sector": item["sector"],
        "zScore": item["zScore"],
        "changePercent": item["changePercent"],
        "investigationStatus": STATUS_PENDING,
        "investigationPlan": [],
        "news": [],
        "evidence": [],
        "finalExplanation": None,
    }
