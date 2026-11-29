from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from string import Template

from .types import Evidence, InvestigationInput, NewsResult

TEMPLATES_DIR = Path(__file__).parent / "prompt_templates"
DEFAULT_NUMBER_OF_NEWS_QUERIES = 2

class NewsQueryInput(InvestigationInput):
    investigationPlan: list[str]


class EvidenceValidationInput(InvestigationInput):
    investigationPlan: list[str]
    news: list[NewsResult]


class FinalExplanationInput(InvestigationInput):
    evidence: list[Evidence]

# ---------- helpers ----------

def render(name: str, **values: object) -> str:
    text = (TEMPLATES_DIR / f"{name}.txt").read_text(encoding="utf-8")
    return Template(text).substitute(**values).strip()  # KeyError if a variable is missing


def numbered(lines: list[str]) -> str:
    return "\n".join(f"{i + 1}. {line}" for i, line in enumerate(lines))


def direction_word(change_percent: float) -> str:
    return "rose" if change_percent >= 0 else "fell"

# ---------- prompts ----------

def investigation_plan_prompt(item: InvestigationInput) -> str:
    return render(
        "investigation_plan",
        sector=item["sector"],
        symbol=item["symbol"],
        change_percent=f"{item['changePercent']:.2f}",  # signed, as before
        z_score=f"{item['zScore']:.2f}",
    )


def news_query_prompt(
    item: NewsQueryInput,
    number_of_queries: int = DEFAULT_NUMBER_OF_NEWS_QUERIES,
    today: str | None = None,
) -> str:
    return render(
        "news_query",
        today=today or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        sector=item["sector"],
        symbol=item["symbol"],
        direction=direction_word(item["changePercent"]),
        change_percent=f"{abs(item['changePercent']):.2f}",
        plan=numbered(item["investigationPlan"]),
        number_of_queries=number_of_queries,
    )


def evidence_validation_prompt(item: EvidenceValidationInput) -> str:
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


def final_explanation_prompt(item: FinalExplanationInput) -> str:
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