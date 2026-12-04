"""Prompt construction for each step of the investigation graph."""

from __future__ import annotations

from datetime import UTC, datetime
from importlib.resources import files
from string import Template

from ..domain.constants import DEFAULT_NUMBER_OF_NEWS_QUERIES
from .state import AgentState


def render(name: str, **values: object) -> str:
    """Render a prompt template by name.

    A missing substitution raises ``KeyError`` so prompt/template drift fails
    loudly rather than silently producing an incomplete prompt.
    """
    template = files(__package__) / "prompt_templates" / f"{name}.txt"
    text = template.read_text(encoding="utf-8")
    return Template(text).substitute(**values).strip()


def numbered(lines: list[str]) -> str:
    """Format ``lines`` as a numbered list."""
    return "\n".join(f"{i + 1}. {line}" for i, line in enumerate(lines))


def direction_word(change_percent: float) -> str:
    """Return the plain-language direction for a price change."""
    return "rose" if change_percent >= 0 else "fell"


def investigation_plan_prompt(item: AgentState) -> str:
    return render(
        "investigation_plan",
        sector=item["sector"],
        symbol=item["symbol"],
        change_percent=f"{item['changePercent']:.2f}",
        z_score=f"{item['zScore']:.2f}",
    )


def news_query_prompt(
    item: AgentState,
    number_of_queries: int = DEFAULT_NUMBER_OF_NEWS_QUERIES,
    today: str | None = None,
) -> str:
    return render(
        "news_query",
        today=today or datetime.now(UTC).strftime("%Y-%m-%d"),
        sector=item["sector"],
        symbol=item["symbol"],
        direction=direction_word(item["changePercent"]),
        change_percent=f"{abs(item['changePercent']):.2f}",
        plan=numbered(item["investigationPlan"]),
        number_of_queries=number_of_queries,
    )


def evidence_validation_prompt(item: AgentState) -> str:
    articles_list = "\n\n".join(
        f"{i + 1}. Title: {a['title']}\n"
        f"   Source: {a['source']} | Published: {a['publishedAt']}\n"
        f"   Snippet: {a['snippet']}\n"
        f"   URL: {a['url']}"
        for i, a in enumerate(item["news"])
    )
    return render(
        "evidence_validation",
        sector=item["sector"],
        symbol=item["symbol"],
        direction=direction_word(item["changePercent"]),
        change_percent=f"{abs(item['changePercent']):.2f}",
        plan=numbered(item["investigationPlan"]),
        articles_list=articles_list,
    )


def final_explanation_prompt(item: AgentState) -> str:
    evidence_list = "\n\n".join(
        f"{i + 1}. Title: {e['title']}\n"
        f"   URL: {e['url']}\n"
        f"   Relevance: {e['relevance']}\n"
        f"   Note: {e['reason']}"
        for i, e in enumerate(item["evidence"])
    )
    return render(
        "final_explanation",
        sector=item["sector"],
        symbol=item["symbol"],
        direction=direction_word(item["changePercent"]),
        change_percent=f"{abs(item['changePercent']):.2f}",
        z_score=f"{item['zScore']:.2f}",
        evidence_list=evidence_list,
    )
