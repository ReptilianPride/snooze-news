"""Parsing and validation of LLM responses.

The model is asked for bare JSON, but it occasionally wraps output in Markdown
fences. These helpers accept that envelope while validating the payload shape
before it reaches the graph state.
"""

from __future__ import annotations

import json
import logging

from ..domain.constants import MAX_EVIDENCE, MAX_FINAL_STORIES, MIN_RELEVANCE
from ..domain.models import Evidence, FinalExplanation, FinalStory, NewsResult
from ..errors import LlmResponseError

logger = logging.getLogger(__name__)


def strip_code_fences(raw: str) -> str:
    """Remove a surrounding Markdown code fence, if present."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned[3:]
        if cleaned[:4].lower() == "json":
            cleaned = cleaned[4:]
    if cleaned.rstrip().endswith("```"):
        cleaned = cleaned.rstrip()[:-3]
    return cleaned.strip()


def parse_json_array(raw: str) -> list[str]:
    """Parse a JSON array of strings."""
    parsed = json.loads(strip_code_fences(raw))
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise LlmResponseError("LLM did not return a JSON array of strings")
    return parsed


def parse_evidence(raw: str, news: list[NewsResult]) -> list[Evidence]:
    """Validate model-selected evidence against the retrieved articles."""
    parsed = json.loads(strip_code_fences(raw))

    if not isinstance(parsed, list):
        raise LlmResponseError("LLM did not return a JSON array for evidence")

    by_url = {article["url"]: article for article in news}
    seen: set[str] = set()
    validated: list[Evidence] = []

    for index, item in enumerate(parsed):
        if not isinstance(item, dict):
            raise LlmResponseError(f"Evidence item {index} is not an object")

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
            raise LlmResponseError(
                f"Evidence item {index} is missing or has invalid required fields"
            )

        article = by_url.get(url)
        if article is None:
            logger.warning("Dropped evidence with unknown URL: %s", url)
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
    """Validate the final explanation and attach trusted article metadata."""
    parsed = json.loads(strip_code_fences(raw))

    if not isinstance(parsed, dict):
        raise LlmResponseError("LLM did not return a JSON object for the explanation")

    headline = parsed.get("headline")
    summary = parsed.get("summary")
    stories_raw = parsed.get("stories")

    if not isinstance(headline, str) or not isinstance(summary, str):
        raise LlmResponseError("Explanation is missing a string headline or summary")
    if not isinstance(stories_raw, list):
        raise LlmResponseError("Explanation stories is not an array")

    by_url = {item["url"]: item for item in evidence}
    used: set[str] = set()
    stories: list[FinalStory] = []

    for index, story in enumerate(stories_raw):
        if not isinstance(story, dict):
            logger.warning("Rejected story %d: not an object", index)
            continue

        url = story.get("url")
        story_summary = story.get("summary")
        if not isinstance(url, str) or not isinstance(story_summary, str):
            logger.warning("Rejected story %d: missing url or summary", index)
            continue

        article = by_url.get(url)
        if article is None or url in used:
            logger.warning("Rejected story %d: unmatched or repeated URL %s", index, url)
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
        raise LlmResponseError("No story matched a validated article")

    return {
        "headline": headline,
        "summary": summary,
        "stories": stories[:MAX_FINAL_STORIES],
    }
