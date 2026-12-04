from __future__ import annotations

import pytest
import requests
import responses

from sector_ingest.clients.news import NEWSDATA_BASE_URL, NewsDataClient
from sector_ingest.errors import ExternalServiceError


@responses.activate
def test_search_news_maps_payload() -> None:
    responses.add(
        responses.GET,
        NEWSDATA_BASE_URL,
        status=200,
        json={
            "results": [
                {
                    "title": "Tariffs",
                    "link": "https://example.com/a",
                    "source_id": "example",
                    "pubDate": "2026-10-09 13:21:35",
                    "description": "Details",
                }
            ]
        },
    )

    articles = NewsDataClient("key").search_news("tariffs")

    assert articles == [
        {
            "title": "Tariffs",
            "url": "https://example.com/a",
            "source": "example",
            "publishedAt": "2026-10-09 13:21:35",
            "snippet": "Details",
        }
    ]


@responses.activate
def test_search_news_treats_missing_results_as_empty() -> None:
    responses.add(responses.GET, NEWSDATA_BASE_URL, status=200, json={})

    assert NewsDataClient("key").search_news("tariffs") == []


@responses.activate
def test_search_news_raises_on_http_error() -> None:
    for _ in range(4):
        responses.add(responses.GET, NEWSDATA_BASE_URL, status=500, body="boom")

    with pytest.raises(ExternalServiceError, match="Newsdata.io request failed"):
        NewsDataClient("key").search_news("tariffs")


def test_search_many_handles_no_queries() -> None:
    results, errors = NewsDataClient("key").search_many([])

    assert results == []
    assert errors == []


def _article(url: str = "https://example.com/a") -> dict:
    return {
        "title": "Title",
        "url": url,
        "source": "Source",
        "publishedAt": "2026-10-09 13:21:35",
        "snippet": "Snippet",
    }


def test_search_many_preserves_order_and_all_settled_errors(monkeypatch) -> None:
    client = NewsDataClient("key")
    article = _article()

    def fake_search(query: str) -> list[dict]:
        if query == "bad":
            raise RuntimeError("query failed")
        return [article]

    monkeypatch.setattr(client, "search_news", fake_search)

    results, errors = client.search_many(["first", "bad", "third"])

    assert results == [[article], None, [article]]
    assert errors[0] is None
    assert isinstance(errors[1], RuntimeError)
    assert errors[2] is None


def test_search_news_sanitizes_transport_error(monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise requests.ConnectionError("https://newsdata.io?apiKey=supersecret")

    monkeypatch.setattr("sector_ingest.clients.news.get_with_retry", fail)

    with pytest.raises(ExternalServiceError) as exc_info:
        NewsDataClient("supersecret").search_news("query")

    assert "supersecret" not in str(exc_info.value)
    assert "ConnectionError" in str(exc_info.value)
