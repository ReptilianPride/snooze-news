from __future__ import annotations
from typing import Literal, NotRequired, TypedDict

class DailyBar(TypedDict):
    date: str
    close: float

class AnomalyResult(TypedDict):
    currentReturn: float
    baselineMean: float
    baselineStd: float
    zScore: float
    isAnomaly: bool

class SectorSnapshot(TypedDict):
    symbol: str
    name: str
    price: float | None
    previousClose: float | None
    changePercent: float | None
    weekAgoClose: float | None
    weeklyChangePercent: float | None
    asOf: str | None
    history: list[DailyBar]
    anomaly: AnomalyResult | None
    error: NotRequired[str]

class NewsResult(TypedDict):
    title: str
    url: str
    source: str
    publishedAt: str
    snippet: str

class Evidence(TypedDict):
    title: str
    url: str
    source: str
    publishedAt: str
    snippet: str
    relevance: float
    sectorRelevance: bool
    reason: str

class FinalStory(TypedDict):
    title: str
    url: str
    source: str
    publishedAt: str
    summary: str

class FinalExplanation(TypedDict):
    headline: str
    summary: str
    stories: list[FinalStory]

SectorOutcome = Literal[
    "stories",
    "no_relevant_news",
    "news_api_failed",
    "llm_failed",
    "unexpected_error"
]

class SectorResult(TypedDict):
    symbol: str
    sector: str
    outcome: SectorOutcome
    status: str
    message: str
    headline: str
    summary: str
    stories: list[FinalStory]

class InvestigationInput(TypedDict):
    symbol: str
    sector: str
    zScore: float
    changePercent: float