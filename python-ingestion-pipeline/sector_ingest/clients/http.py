"""HTTP session and retry helpers shared by external-service clients."""

from __future__ import annotations

import time

import requests

RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_RETRY_DELAY_SECONDS = 30.0


def build_session(headers: dict[str, str] | None = None) -> requests.Session:
    """Create a requests session, optionally with default headers."""
    session = requests.Session()
    if headers:
        session.headers.update(headers)
    return session


def error_body(response: requests.Response, limit: int = 500) -> str:
    """Return a bounded response body suitable for an error message."""
    return response.text[:limit] if response.text else "<no body>"


def _retry_delay(response: requests.Response | None, attempt: int, backoff: float) -> float:
    if response is not None:
        retry_after: str | None = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), MAX_RETRY_DELAY_SECONDS)
            except ValueError:
                pass
    return float(min(backoff * (2**attempt), MAX_RETRY_DELAY_SECONDS))


def get_with_retry(
    session: requests.Session,
    url: str,
    *,
    params: dict[str, str | int] | None = None,
    timeout: float = 30.0,
    retries: int = 3,
    backoff: float = 1.0,
) -> requests.Response:
    """GET a URL, retrying transient transport and status failures."""
    last_exc: requests.RequestException | None = None
    last_response: requests.Response | None = None

    for attempt in range(retries + 1):
        try:
            response = session.get(url, params=params, timeout=timeout)
        except requests.RequestException as exc:
            last_exc = exc
            if attempt >= retries:
                raise
            time.sleep(_retry_delay(None, attempt, backoff))
            continue

        last_response = response
        if response.status_code in RETRY_STATUSES and attempt < retries:
            time.sleep(_retry_delay(response, attempt, backoff))
            continue

        return response

    if last_exc is not None:
        raise last_exc
    if last_response is not None:
        return last_response
    raise RuntimeError("Request failed without a response")
