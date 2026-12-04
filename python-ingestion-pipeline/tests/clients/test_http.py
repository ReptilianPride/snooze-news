from __future__ import annotations

import pytest
import requests
import responses

from sector_ingest.clients.http import build_session, error_body, get_with_retry

URL = "https://example.com/data"


@responses.activate
def test_get_with_retry_returns_success(monkeypatch) -> None:
    monkeypatch.setattr("sector_ingest.clients.http.time.sleep", lambda _: None)
    responses.add(responses.GET, URL, status=500, body="temporary")
    responses.add(responses.GET, URL, status=200, body="ok")

    response = get_with_retry(build_session(), URL, retries=1)

    assert response.status_code == 200
    assert response.text == "ok"
    assert len(responses.calls) == 2


@responses.activate
def test_get_with_retry_returns_last_response_when_exhausted(monkeypatch) -> None:
    monkeypatch.setattr("sector_ingest.clients.http.time.sleep", lambda _: None)
    for _ in range(2):
        responses.add(responses.GET, URL, status=503, body="down")

    response = get_with_retry(build_session(), URL, retries=1)

    assert response.status_code == 503
    assert len(responses.calls) == 2


def test_error_body_is_bounded_and_falls_back() -> None:
    class Response:
        def __init__(self, text: str) -> None:
            self.text = text

    assert error_body(Response("abcdef"), limit=3) == "abc"
    assert error_body(Response("")) == "<no body>"


@responses.activate
def test_get_with_retry_retries_transport_errors(monkeypatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("sector_ingest.clients.http.time.sleep", sleeps.append)
    for _ in range(2):
        responses.add(responses.GET, URL, body=requests.ConnectionError("boom"))

    with pytest.raises(requests.ConnectionError):
        get_with_retry(build_session(), URL, retries=1)

    assert len(responses.calls) == 2
    assert sleeps == [1.0]


@responses.activate
def test_get_with_retry_honours_retry_after(monkeypatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("sector_ingest.clients.http.time.sleep", sleeps.append)
    responses.add(responses.GET, URL, status=500, headers={"Retry-After": "2"})
    responses.add(responses.GET, URL, status=200, body="ok")

    response = get_with_retry(build_session(), URL, retries=1)

    assert response.status_code == 200
    assert sleeps == [2.0]
