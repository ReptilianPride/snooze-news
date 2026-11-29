from __future__ import annotations

import json
from typing import Any

from langgraph.graph import END, START, StateGraph

from .agent_state import AgentState
from .llm import LLMClient
from .news import NewsDataClient
from .prompts import (
    evidence_validation_prompt,
    final_explanation_prompt,
    investigation_plan_prompt,
    news_query_prompt,
)
from .types import Evidence, FinalExplanation, FinalStory, NewsResult

MIN_RELEVANCE = 0.5
MAX_EVIDENCE = 5


def _strip_fences(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned[3:]
        if cleaned[:4].lower() == "json":
            cleaned = cleaned[4:]
    if cleaned.rstrip().endswith("```"):
        cleaned = cleaned.rstrip()[:-3]
    return cleaned.strip()


def parse_json_array(raw: str) -> list[str]:
    parsed = json.loads(_strip_fences(raw))
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise ValueError("LLM did not return a JSON array of strings")
    return parsed


def parse_evidence(raw: str, news: list[NewsResult]) -> list[Evidence]:
    parsed = json.loads(_strip_fences(raw))

    if not isinstance(parsed, list):
        raise ValueError("LLM did not return a JSON array for evidence")

    by_url = {article["url"]: article for article in news}
    seen: set[str] = set()
    validated: list[Evidence] = []

    for index, item in enumerate(parsed):
        if not isinstance(item, dict):
            raise ValueError(f"Evidence item {index} is not an object")

        url = item.get("url")
        relevance = item.get("relevance")
        sector_relevance = item.get("sectorRelevance")
        reason = item.get("reason")

        if (
            not isinstance(url, str)
            or not isinstance(relevance, (int, float))
            or isinstance(relevance, bool)
            or not isinstance(sector_relevance, bool)
            or not isinstance(reason, str)
        ):
            raise ValueError(
                f"Evidence item {index} is missing or has invalid required fields"
            )

        article = by_url.get(url)
        if article is None:
            print(f"[parse_evidence] dropped unknown URL: {url}")
            continue
        if url in seen:
            continue
        seen.add(url)

        validated.append(
            {
                "title": article["title"],
                "url": article["url"],
                "source": article["source"],
                "publishedAt": article["publishedAt"],
                "snippet": article["snippet"],
                "relevance": float(relevance),
                "sectorRelevance": sector_relevance,
                "reason": reason,
            }
        )

    filtered = [
        item
        for item in validated
        if item["sectorRelevance"] and MIN_RELEVANCE <= item["relevance"] <= 1
    ]
    filtered.sort(key=lambda item: item["relevance"], reverse=True)
    return filtered[:MAX_EVIDENCE]


def parse_final_explanation(raw: str, evidence: list[Evidence]) -> FinalExplanation:
    parsed = json.loads(_strip_fences(raw))

    if not isinstance(parsed, dict):
        raise ValueError("LLM did not return a JSON object for the explanation")

    headline = parsed.get("headline")
    summary = parsed.get("summary")
    stories_raw = parsed.get("stories")

    if not isinstance(headline, str) or not isinstance(summary, str):
        raise ValueError("Explanation is missing a string headline or summary")
    if not isinstance(stories_raw, list):
        raise ValueError("Explanation stories is not an array")

    by_url = {item["url"]: item for item in evidence}
    used: set[str] = set()
    stories: list[FinalStory] = []

    for index, story in enumerate(stories_raw):
        if not isinstance(story, dict):
            print(f"[parse_final_explanation] story {index} rejected: not an object")
            continue

        url = story.get("url")
        story_summary = story.get("summary")
        if not isinstance(url, str) or not isinstance(story_summary, str):
            print(
                f"[parse_final_explanation] story {index} rejected: missing url or summary"
            )
            continue

        article = by_url.get(url)
        if article is None or url in used:
            print(
                f"[parse_final_explanation] story {index} rejected: "
                f"unmatched or repeated URL {url}"
            )
            continue

        used.add(url)
        stories.append(
            {
                "title": article["title"],
                "url": article["url"],
                "source": article["source"],
                "publishedAt": article["publishedAt"],
                "summary": story_summary,
            }
        )

    if not stories:
        raise ValueError("No story matched a validated article")

    return {
        "headline": headline,
        "summary": summary,
        "stories": stories[:4],
    }


def build_investigation_graph(llm: LLMClient, news_client: NewsDataClient, number_of_news_queries:int = 2):
    def investigate(state: AgentState) -> dict[str, Any]:
        try:
            raw = llm.ask(investigation_plan_prompt(state))
            plan = parse_json_array(raw)
            return {
                "investigationStatus": "plan_generated",
                "investigationPlan": plan,
            }
        except Exception as exc:  # noqa: BLE001 - mirror TS node failure handling
            print(f"[investigate_node] failed: {exc}")
            return {
                "investigationStatus": "plan_failed",
                "investigationPlan": [],
            }

    def search_news_node(state: AgentState) -> dict[str, Any]:
        if state.get("investigationStatus") != "plan_generated":
            return {}

        try:
            raw = llm.ask(news_query_prompt(state, number_of_news_queries))
            queries = parse_json_array(raw)
            symbol = state.get("symbol", "?")

            print(f"[{symbol}] Queries ({len(queries)}): {queries}")

            results, errors = news_client.search_many(queries)
            for index, error in enumerate(errors):
                if error is not None:
                    query = queries[index] if index < len(queries) else "?"
                    print(f"[{symbol}] Query \"{query}\" failed: {error}")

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

            print(f"[{symbol}] Raw articles after dedupe: {len(news)}")

            return {
                "investigationStatus": "news_retrieved",
                "news": news,
            }
        except Exception as exc:  # noqa: BLE001 - mirror TS node failure handling
            print(f"[search_news_node] failed: {exc}")
            return {"investigationStatus": "news_search_failed"}

    def validate_evidence_node(state: AgentState) -> dict[str, Any]:
        if state.get("investigationStatus") != "news_retrieved":
            return {}

        news = state.get("news") or []
        if len(news) == 0:
            return {"investigationStatus": "no_relevant_evidence", "evidence": []}

        try:
            raw = llm.ask(evidence_validation_prompt(state))
            evidence = parse_evidence(raw, news)
            return {
                "investigationStatus": (
                    "evidence_validated" if evidence else "no_relevant_evidence"
                ),
                "evidence": evidence,
            }
        except Exception as exc:  # noqa: BLE001 - mirror TS node failure handling
            print(f"[validate_evidence_node] failed: {exc}")
            return {
                "investigationStatus": "evidence_validation_failed",
                "evidence": [],
            }

    def generate_explanation_node(state: AgentState) -> dict[str, Any]:
        if state.get("investigationStatus") != "evidence_validated":
            return {}

        try:
            raw = llm.ask(final_explanation_prompt(state))
            final_explanation = parse_final_explanation(raw, state["evidence"])
            return {
                "investigationStatus": "explanation_generated",
                "finalExplanation": final_explanation,
            }
        except Exception as exc:  # noqa: BLE001 - mirror TS node failure handling
            print(f"[generate_explanation_node] failed: {exc}")
            return {
                "investigationStatus": "explanation_failed",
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

    return graph.compile()
