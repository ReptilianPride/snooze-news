"""LangGraph wiring for the sector investigation workflow."""

from __future__ import annotations

import logging
from typing import Any, cast

from langgraph.graph import END, START, StateGraph

from ..domain.constants import (
    DEFAULT_NUMBER_OF_NEWS_QUERIES,
    STATUS_EVIDENCE_VALIDATED,
    STATUS_EVIDENCE_VALIDATION_FAILED,
    STATUS_EXPLANATION_FAILED,
    STATUS_EXPLANATION_GENERATED,
    STATUS_NEWS_RETRIEVED,
    STATUS_NEWS_SEARCH_FAILED,
    STATUS_NO_RELEVANT_EVIDENCE,
    STATUS_PLAN_FAILED,
    STATUS_PLAN_GENERATED,
)
from ..domain.models import Evidence, FinalExplanation, NewsResult
from ..protocols import LLM, GraphInvoker, NewsSearch
from .parsing import parse_evidence, parse_final_explanation, parse_json_array
from .prompts import (
    evidence_validation_prompt,
    final_explanation_prompt,
    investigation_plan_prompt,
    news_query_prompt,
)
from .state import AgentState

logger = logging.getLogger(__name__)


def build_investigation_graph(
    llm: LLM,
    news_client: NewsSearch,
    number_of_news_queries: int = DEFAULT_NUMBER_OF_NEWS_QUERIES,
) -> GraphInvoker:
    """Build and compile the investigation graph."""

    def investigate(state: AgentState) -> dict[str, Any]:
        try:
            raw = llm.ask(investigation_plan_prompt(state))
            plan = parse_json_array(raw)
            return {
                "investigationStatus": STATUS_PLAN_GENERATED,
                "investigationPlan": plan,
            }
        except Exception as exc:  # noqa: BLE001 - expected node failure boundary
            logger.warning("[investigate] failed: %s", exc, exc_info=True)
            return {
                "investigationStatus": STATUS_PLAN_FAILED,
                "investigationPlan": [],
            }

    def search_news_node(state: AgentState) -> dict[str, Any]:
        if state.get("investigationStatus") != STATUS_PLAN_GENERATED:
            return {}

        try:
            raw = llm.ask(news_query_prompt(state, number_of_news_queries))
            queries = parse_json_array(raw)
            symbol = state.get("symbol", "?")

            logger.info("[%s] Queries (%d): %s", symbol, len(queries), queries)

            results, errors = news_client.search_many(queries)
            for index, error in enumerate(errors):
                if error is not None:
                    query = queries[index] if index < len(queries) else "?"
                    logger.warning('[%s] Query "%s" failed: %s', symbol, query, error)

            fulfilled = [batch for batch in results if batch is not None]
            if not fulfilled:
                raise RuntimeError("All news searches failed")

            seen: set[str] = set()
            news: list[NewsResult] = []
            for batch in fulfilled:
                for article in batch:
                    url = article.get("url")
                    if not url or url in seen:
                        continue
                    seen.add(url)
                    news.append(article)

            logger.info("[%s] Raw articles after dedupe: %d", symbol, len(news))

            return {
                "investigationStatus": STATUS_NEWS_RETRIEVED,
                "news": news,
            }
        except Exception as exc:  # noqa: BLE001 - expected node failure boundary
            logger.warning("[search_news] failed: %s", exc, exc_info=True)
            return {"investigationStatus": STATUS_NEWS_SEARCH_FAILED}

    def validate_evidence_node(state: AgentState) -> dict[str, Any]:
        if state.get("investigationStatus") != STATUS_NEWS_RETRIEVED:
            return {}

        news = state.get("news") or []
        if len(news) == 0:
            return {"investigationStatus": STATUS_NO_RELEVANT_EVIDENCE, "evidence": []}

        try:
            raw = llm.ask(evidence_validation_prompt(state))
            evidence = parse_evidence(raw, news)
            return {
                "investigationStatus": (
                    STATUS_EVIDENCE_VALIDATED if evidence else STATUS_NO_RELEVANT_EVIDENCE
                ),
                "evidence": evidence,
            }
        except Exception as exc:  # noqa: BLE001 - expected node failure boundary
            logger.warning("[validate_evidence] failed: %s", exc, exc_info=True)
            return {
                "investigationStatus": STATUS_EVIDENCE_VALIDATION_FAILED,
                "evidence": [],
            }

    def generate_explanation_node(state: AgentState) -> dict[str, Any]:
        if state.get("investigationStatus") != STATUS_EVIDENCE_VALIDATED:
            return {}

        try:
            raw = llm.ask(final_explanation_prompt(state))
            evidence: list[Evidence] = state["evidence"]
            final_explanation: FinalExplanation = parse_final_explanation(raw, evidence)
            return {
                "investigationStatus": STATUS_EXPLANATION_GENERATED,
                "finalExplanation": final_explanation,
            }
        except Exception as exc:  # noqa: BLE001 - expected node failure boundary
            logger.warning("[generate_explanation] failed: %s", exc, exc_info=True)
            return {
                "investigationStatus": STATUS_EXPLANATION_FAILED,
                "finalExplanation": None,
            }

    graph = StateGraph(AgentState)
    graph.add_node("investigate", investigate)
    graph.add_node("searchNews", search_news_node)
    graph.add_node("validateEvidence", validate_evidence_node)
    graph.add_node("generateExplanation", generate_explanation_node)
    graph.add_edge(START, "investigate")
    graph.add_edge("investigate", "searchNews")
    graph.add_edge("searchNews", "validateEvidence")
    graph.add_edge("validateEvidence", "generateExplanation")
    graph.add_edge("generateExplanation", END)

    return cast(GraphInvoker, graph.compile())
