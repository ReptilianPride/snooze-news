from __future__ import annotations

from datetime import datetime, timezone
from typing import TypedDict

from .types import Evidence, InvestigationInput, NewsResult

DEFAULT_NUMBER_OF_NEWS_QUERIES = 2


class NewsQueryInput(InvestigationInput):
    investigationPlan: list[str]


class EvidenceValidationInput(InvestigationInput):
    investigationPlan: list[str]
    news: list[NewsResult]


class FinalExplanationInput(InvestigationInput):
    evidence: list[Evidence]


def investigation_plan_prompt(item: InvestigationInput) -> str:
    return f"""
You are helping investigate an unusual move in a US stock market sector ETF.

Sector: {item['sector']}
Ticker: {item['symbol']}
Price change: {item['changePercent']:.2f}%
Z-score: {item['zScore']:.2f} (statistical significance vs its 30-day baseline — this is already calculated, do not recalculate or second-guess it)

Produce a short investigation plan: 3-5 concrete steps someone would take to find out what likely caused this move (e.g. checking sector news, major constituent companies, macro events). Do not attempt to explain the cause yourself yet — only plan how to investigate it.

Respond with ONLY a JSON array of strings, no markdown, no commentary. Example:
["Check recent market context for Industrials", "Search for recent events affecting the Industrials sector", "Identify major companies or subsectors potentially contributing to the move"]
    """


def news_query_prompt(item: NewsQueryInput, number_of_queries: int = DEFAULT_NUMBER_OF_NEWS_QUERIES) -> str:
    direction = "rose" if item["changePercent"] >= 0 else "fell"
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    return f"""
Today's date is {today}. The {item['sector']} sector ({item['symbol']}) {direction} {abs(item['changePercent']):.2f}% today, more than its usual daily movement.

Investigation plan for context:
{chr(10).join(f"{i + 1}. {p}" for i, p in enumerate(item['investigationPlan']))}

Your job: come up with {number_of_queries} news search queries most likely to surface the real-world reason for this move. The news must be from the last 48 hours. Each query must come from a DIFFERENT angle, chosen from:
- macro data or interest rates (jobs, inflation, Fed, yields)
- policy, tariffs or regulation
- sector-wide business news (orders, demand, supply chain, major company earnings)
- a stock market wrap (e.g. "stocks close Dow industrials")
- geopolitical events or disasters

Each query should be short (2-4 plain words) and describe a single concept or event, not a company name paired with a jargon term, and not multiple entities joined together (e.g. prefer "industrial tariffs" over "Caterpillar Honeywell earnings guidance").

Respond with ONLY a JSON array of exactly {number_of_queries} strings, no markdown, no commentary. Example:
["industrial sector tariffs", "manufacturing PMI report"]
    """


def evidence_validation_prompt(item: EvidenceValidationInput) -> str:
    direction = "rose" if item["changePercent"] >= 0 else "fell"
    articles_list = "\n\n".join(
        f"{i + 1}. Title: {article['title']}\n"
        f"    Source: {article['source']} | Published: {article['publishedAt']}\n"
        f" Snippet: {article['snippet']}\n"
        f" URL: {article['url']}"
        for i, article in enumerate(item["news"])
    )

    return f"""
The {item['sector']} sector ({item['symbol']}) {direction} {abs(item['changePercent']):.2f}% today, more than its usual daily movement.

Investigation plan:
{chr(10).join(f"{i + 1}. {p}" for i, p in enumerate(item['investigationPlan']))}

Retrieved news articles:
{articles_list}

Evaluate every article above for usefulness to someone monitoring this sector. Do not assume an article is relevant just because it mentions the sector name or a related keyword. Prefer recent, sector-specific news that would be useful to someone following this sector, including policy, earnings, macro data, geopolitical events, regulatory decisions, supply chains, major business developments, or other meaningful developments.

Select up to 5 of the most useful and relevant articles. The articles do not need to explain or cause the sector's price movement. If only 1 or 2 are genuinely relevant, return only those. If none are relevant, return an empty array []. Never include an article just to reach a minimum count.
Every article you include must have sectorRelevance set to true 

Respond with ONLY a JSON array, no markdown, no commentary, in this exact shape:
[
  {{
    "title": "...",
    "url": "...",
    "relevance": 0.92,
    "sectorRelevance": true,
    "reason": "..."
  }}
]
    """


def final_explanation_prompt(item: FinalExplanationInput) -> str:
    direction = "rose" if item["changePercent"] >= 0 else "fell"
    evidence_list = "\n\n".join(
        f"{i + 1}. Title: {evidence['title']}\n"
        f" URL: {evidence['url']}\n"
        f" Relevance: {evidence['relevance']}\n"
        f" Note: {evidence['reason']}"
        for i, evidence in enumerate(item["evidence"])
    )

    return f"""
You are writing a short briefing for someone following the {item['sector']} sector.

Context only (do NOT try to explain it): the sector ETF {item['symbol']} {direction} {abs(item['changePercent']):.2f}% today (z-score {item['zScore']:.2f}).

Validated news evidence:
{evidence_list}

Task: summarise the most important developments for this sector, based on the evidence above.

Rules:
- Use ONLY the supplied evidence. Do not invent facts, numbers, companies or events.
- Focus on the sector and what is happening in it, not on the ETF's price movement.
- Do NOT claim that any news item caused the price movement.
- Never use words like "drove", "boosted", "caused", "led to", "lifted" or "pushed" to link news to the price move. Just report what the news says.
- Mention uncertainty where appropriate (e.g. an article is only loosely related, or evidence is thin).
- Prioritise the strongest and most relevant stories; leave out weak ones.

Plain-language rules:
- Write at a middle-school reading level. Use short sentences (under 20 words) and everyday words.
- Avoid jargon and acronyms (such as PMI, CAGR, yields, ETF, z-score). If a term is unavoidable, explain it in a few plain words.
- Do not mention the z-score or statistics in the output.
- Say what happened and why it matters to the sector, in simple terms.
- Headline: one plain sentence, under 12 words.
- Summary: 2 short sentences.
- At most 4 stories, each with a short plain title and a 1-sentence summary.

Respond with ONLY a JSON object, no markdown, no commentary, in this exact shape:
{{
  "headline": "...",
  "summary": "...",
  "stories": [
    {{ "url": "...", "summary": "..." }}
  ]
}}
    """
