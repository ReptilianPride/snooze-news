"""Typing protocols for the seams between orchestration and infrastructure.

These are structural contracts only; they do not add runtime dependencies.
"""

from __future__ import annotations

from typing import Any, Protocol

from .domain.models import NewsResult, SectorResult


class LLM(Protocol):
    """Object able to answer a text prompt."""

    def ask(self, prompt: str) -> str: ...


class NewsSearch(Protocol):
    """Object able to run several news queries concurrently."""

    def search_many(
        self, queries: list[str]
    ) -> tuple[list[list[NewsResult] | None], list[Exception | None]]: ...


class ResultStore(Protocol):
    """Persistence operations used by the ingestion runner."""

    def create_run(self, model: str | None = None) -> str | None: ...

    def finish_run(
        self,
        run_id: str | None,
        *,
        sectors_processed: int,
        articles_inserted: int,
        articles_updated: int,
        failed_sectors: list[dict[str, str]],
    ) -> None: ...

    def save_result(self, result: SectorResult) -> dict[str, int]: ...


class GraphInvoker(Protocol):
    """Object able to invoke a compiled investigation graph."""

    def invoke(self, state: Any) -> Any: ...
