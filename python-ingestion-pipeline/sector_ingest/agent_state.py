from __future__ import annotations

from typing import TypedDict

from .types import Evidence, FinalExplanation, InvestigationInput, NewsResult


class AgentState(InvestigationInput, total=False):
    investigationStatus: str
    investigationPlan: list[str]
    news: list[NewsResult]
    evidence: list[Evidence]
    finalExplanation: FinalExplanation | None


def initial_state(item: InvestigationInput) -> AgentState:
    return {
        "symbol": item["symbol"],
        "sector": item["sector"],
        "zScore": item["zScore"],
        "changePercent": item["changePercent"],
        "investigationStatus": "pending",
        "investigationPlan": [],
        "news": [],
        "evidence": [],
        "finalExplanation": None,
    }
