from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from .http import build_session, get_with_retry
from .types import NewsResult

NEWSDATA_BASE_URL = "https://newsdata.io/api/1/latest"


class NewsDataClient:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.session = build_session({"Accept": "application/json"})

    def search_news(self, query: str) -> list[NewsResult]:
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

        if not response.ok:
            body = response.text[:500] if response.text else "<no body>"
            raise RuntimeError(
                f"Newsdata.io request failed ({response.status_code}): {body}"
            )

        data = response.json()
        results = data.get("results")
        if not isinstance(results, list):
            results = []

        return [
            {
                "title": article.get("title") or "",
                "url": article.get("link") or "",
                "source": (
                    article.get("source_id")
                    or article.get("source_name")
                    or "unknown"
                ),
                "publishedAt": article.get("pubDate") or "",
                "snippet": article.get("description") or "",
            }
            for article in results
            if isinstance(article, dict)
        ]

    def search_many(
        self, queries: list[str]
    ) -> tuple[list[list[NewsResult] | None], list[Exception | None]]:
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
