"""Client for the newsdata.io API."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from ..domain.models import NewsResult
from ..errors import ExternalServiceError
from .http import build_session, error_body, get_with_retry

NEWSDATA_BASE_URL = "https://newsdata.io/api/1/latest"


class NewsDataClient:
    """Fetch recent news articles for a set of search queries."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.session = build_session({"Accept": "application/json"})

    def search_news(self, query: str) -> list[NewsResult]:
        """Run a single news query and normalise the response."""
        try:
            response = get_with_retry(
                self.session,
                NEWSDATA_BASE_URL,
                params={
                    "apiKey": self.api_key,
                    "q": query,
                    "language": "en",
                    "sort": "relevancy",
                    "prioritydomain": "top",
                },
                timeout=30.0,
            )
        except requests.RequestException as exc:
            # requests includes the prepared URL (and therefore apiKey) in its
            # exception text; do not propagate that into logs or persistence.
            raise ExternalServiceError(
                f"Newsdata.io request failed: {type(exc).__name__}",
                service="newsdata.io",
            ) from None

        if not response.ok:
            raise ExternalServiceError(
                f"Newsdata.io request failed ({response.status_code}): {error_body(response)}",
                service="newsdata.io",
            )

        data = response.json()
        results = data.get("results")
        if not isinstance(results, list):
            results = []

        return [
            {
                "title": article.get("title") or "",
                "url": article.get("link") or "",
                "source": (article.get("source_id") or article.get("source_name") or "unknown"),
                "publishedAt": article.get("pubDate") or "",
                "snippet": article.get("description") or "",
            }
            for article in results
            if isinstance(article, dict)
        ]

    def search_many(
        self, queries: list[str]
    ) -> tuple[list[list[NewsResult] | None], list[Exception | None]]:
        """Run queries concurrently while preserving input order.

        Returns one result slot and one error slot per query. This mirrors the
        original all-settled behaviour: a failed query does not abort the rest.
        """
        results: list[list[NewsResult] | None] = [None] * len(queries)
        errors: list[Exception | None] = [None] * len(queries)

        if not queries:
            return results, errors

        with ThreadPoolExecutor(max_workers=max(1, len(queries))) as executor:
            future_to_index = {
                executor.submit(self.search_news, query): index
                for index, query in enumerate(queries)
            }
            for future in as_completed(future_to_index):
                index = future_to_index[future]
                try:
                    results[index] = future.result()
                except Exception as exc:  # noqa: BLE001 - preserve allSettled semantics
                    errors[index] = exc

        return results, errors
