from __future__ import annotations

import pytest

from sector_ingest.pipeline.prompts import (
    evidence_validation_prompt,
    final_explanation_prompt,
    investigation_plan_prompt,
    news_query_prompt,
    render,
)
from tests.fakes import ARTICLES, ITEM

EVIDENCE = [
    {
        "title": "Industrial tariffs announced",
        "url": "https://example.com/a",
        "source": "Example",
        "publishedAt": "2026-10-09 13:21:35",
        "snippet": "Tariff details",
        "relevance": 0.92,
        "sectorRelevance": True,
        "reason": "Policy news",
    }
]


def test_investigation_plan_prompt_uses_signed_change() -> None:
    prompt = investigation_plan_prompt(ITEM)

    assert "Industrials" in prompt
    assert "XLI" in prompt
    assert "1.40%" in prompt
    assert "2.10" in prompt


def test_news_query_prompt_formats_plan_and_query_count() -> None:
    prompt = news_query_prompt(
        {**ITEM, "investigationPlan": ["Check tariffs", "Check PMI"]},
        number_of_queries=3,
        today="2026-10-10",
    )

    assert "Today's date is 2026-10-10" in prompt
    assert "1. Check tariffs" in prompt
    assert "2. Check PMI" in prompt
    assert "3 news search queries" in prompt


def test_evidence_validation_prompt_lists_articles() -> None:
    prompt = evidence_validation_prompt(
        {**ITEM, "investigationPlan": ["Check tariffs"], "news": ARTICLES}
    )

    assert "Industrial tariffs announced" in prompt
    assert "https://example.com/a" in prompt


def test_final_explanation_prompt_lists_evidence() -> None:
    prompt = final_explanation_prompt({**ITEM, "evidence": EVIDENCE})

    assert "Relevance: 0.92" in prompt
    assert "Policy news" in prompt


def test_render_raises_for_missing_substitution() -> None:
    with pytest.raises(KeyError):
        render("investigation_plan", sector="Only a sector")
