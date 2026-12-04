from __future__ import annotations

import json

import pytest

from sector_ingest.domain.models import Evidence, NewsResult
from sector_ingest.errors import LlmResponseError
from sector_ingest.pipeline.parsing import (
    parse_evidence,
    parse_final_explanation,
    parse_json_array,
)


def _news(url: str, title: str = "Title") -> NewsResult:
    return {
        "title": title,
        "url": url,
        "source": "source",
        "publishedAt": "2026-10-09 13:21:35",
        "snippet": "snippet",
    }


def test_parse_json_array_with_fence() -> None:
    assert parse_json_array('```json\n["one", "two"]\n```') == ["one", "two"]


def test_parse_json_array_rejects_non_strings() -> None:
    with pytest.raises(LlmResponseError, match="JSON array of strings"):
        parse_json_array('["one", 2]')


def test_parse_evidence_filters_and_deduplicates() -> None:
    news = [_news("https://a"), _news("https://b"), _news("https://c")]
    raw = json.dumps(
        [
            {
                "url": "https://a",
                "relevance": 0.9,
                "sectorRelevance": True,
                "reason": "strong",
            },
            {
                "url": "https://a",
                "relevance": 0.8,
                "sectorRelevance": True,
                "reason": "duplicate",
            },
            {
                "url": "https://unknown",
                "relevance": 0.9,
                "sectorRelevance": True,
                "reason": "unknown",
            },
            {
                "url": "https://b",
                "relevance": 0.6,
                "sectorRelevance": False,
                "reason": "not sector",
            },
            {
                "url": "https://c",
                "relevance": 0.4,
                "sectorRelevance": True,
                "reason": "too low",
            },
        ]
    )

    result = parse_evidence(raw, news)
    assert [item["url"] for item in result] == ["https://a"]
    assert result[0]["relevance"] == 0.9


def test_parse_evidence_rejects_invalid_fields() -> None:
    with pytest.raises(LlmResponseError, match="invalid required fields"):
        parse_evidence(
            json.dumps(
                [
                    {
                        "url": "https://a",
                        "relevance": "high",
                        "sectorRelevance": True,
                        "reason": "bad",
                    }
                ]
            ),
            [_news("https://a")],
        )


def _evidence(url: str) -> Evidence:
    return {
        "title": "Evidence title",
        "url": url,
        "source": "source",
        "publishedAt": "2026-10-09 13:21:35",
        "snippet": "snippet",
        "relevance": 0.9,
        "sectorRelevance": True,
        "reason": "why",
    }


def test_parse_final_explanation_matches_evidence() -> None:
    raw = json.dumps(
        {
            "headline": "Headline",
            "summary": "Summary",
            "stories": [
                {"url": "https://a", "summary": "first"},
                {"url": "https://unknown", "summary": "unknown"},
                {"url": "https://a", "summary": "duplicate"},
            ],
        }
    )

    result = parse_final_explanation(raw, [_evidence("https://a")])
    assert result["headline"] == "Headline"
    assert len(result["stories"]) == 1
    assert result["stories"][0]["title"] == "Evidence title"


def test_parse_final_explanation_requires_a_story() -> None:
    raw = json.dumps({"headline": "H", "summary": "S", "stories": []})
    with pytest.raises(LlmResponseError, match="No story matched"):
        parse_final_explanation(raw, [_evidence("https://a")])
