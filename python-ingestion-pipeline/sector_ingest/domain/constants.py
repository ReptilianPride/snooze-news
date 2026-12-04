"""Domain constants: the sector universe, thresholds, and status vocabulary.

Keeping these values in one module prevents the status/outcome strings from
drifting between the pipeline, result mapping, and persistence layers.
"""

from __future__ import annotations

from .models import InvestigationStatus, Sector, SectorOutcome

SECTORS: tuple[Sector, ...] = (
    {"symbol": "XLK", "name": "Technology"},
    {"symbol": "XLF", "name": "Financials"},
    {"symbol": "XLE", "name": "Energy"},
    {"symbol": "XLV", "name": "Health Care"},
    {"symbol": "XLY", "name": "Consumer Discretionary"},
    {"symbol": "XLP", "name": "Consumer Staples"},
    {"symbol": "XLI", "name": "Industrials"},
    {"symbol": "XLB", "name": "Materials"},
    {"symbol": "XLRE", "name": "Real Estate"},
    {"symbol": "XLC", "name": "Communication Services"},
    {"symbol": "XLU", "name": "Utilities"},
)

ANOMALY_THRESHOLD = 1.0
BASELINE_WINDOW = 31
MIN_RELEVANCE = 0.5
MAX_EVIDENCE = 5
DEFAULT_NUMBER_OF_NEWS_QUERIES = 2
MAX_FINAL_STORIES = 4

OUTCOME_STORIES: SectorOutcome = "stories"
OUTCOME_NO_RELEVANT_NEWS: SectorOutcome = "no_relevant_news"
OUTCOME_NEWS_API_FAILED: SectorOutcome = "news_api_failed"
OUTCOME_LLM_FAILED: SectorOutcome = "llm_failed"
OUTCOME_UNEXPECTED_ERROR: SectorOutcome = "unexpected_error"

SUCCESS_OUTCOMES: frozenset[SectorOutcome] = frozenset({OUTCOME_STORIES, OUTCOME_NO_RELEVANT_NEWS})

# Investigation statuses.
STATUS_PENDING: InvestigationStatus = "pending"
STATUS_PLAN_GENERATED: InvestigationStatus = "plan_generated"
STATUS_PLAN_FAILED: InvestigationStatus = "plan_failed"
STATUS_NEWS_RETRIEVED: InvestigationStatus = "news_retrieved"
STATUS_NEWS_SEARCH_FAILED: InvestigationStatus = "news_search_failed"
STATUS_EVIDENCE_VALIDATED: InvestigationStatus = "evidence_validated"
STATUS_NO_RELEVANT_EVIDENCE: InvestigationStatus = "no_relevant_evidence"
STATUS_EVIDENCE_VALIDATION_FAILED: InvestigationStatus = "evidence_validation_failed"
STATUS_EXPLANATION_GENERATED: InvestigationStatus = "explanation_generated"
STATUS_EXPLANATION_FAILED: InvestigationStatus = "explanation_failed"
STATUS_CRASHED: InvestigationStatus = "crashed"

LLM_FAILURE_STATUSES: frozenset[InvestigationStatus] = frozenset(
    {
        STATUS_PLAN_FAILED,
        STATUS_EVIDENCE_VALIDATION_FAILED,
        STATUS_EXPLANATION_FAILED,
    }
)
