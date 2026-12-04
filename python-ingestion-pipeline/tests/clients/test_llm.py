from __future__ import annotations

import pytest
import responses

from sector_ingest.clients.llm import LLMClient
from sector_ingest.config import Settings
from sector_ingest.errors import ExternalServiceError

BASE_URL = "http://localhost:4096"


def _settings() -> Settings:
    return Settings(
        opencode_base_url=BASE_URL,
        opencode_provider_id="opencode",
        opencode_model_id="model",
        newsdata_api_key="news-key",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-key",
        number_of_queries=2,
    )


@responses.activate
def test_ask_joins_text_parts() -> None:
    responses.add(responses.POST, f"{BASE_URL}/session", json={"id": "session-1"})
    responses.add(
        responses.POST,
        f"{BASE_URL}/session/session-1/message",
        json={
            "parts": [
                {"type": "text", "text": "Hello"},
                {"type": "tool", "text": "ignored"},
                {"type": "text", "text": "world"},
            ]
        },
    )

    assert LLMClient(_settings()).ask("prompt") == "Hello\nworld"


@responses.activate
def test_ask_raises_when_session_creation_fails() -> None:
    responses.add(responses.POST, f"{BASE_URL}/session", status=500)

    with pytest.raises(ExternalServiceError, match="failed to create session"):
        LLMClient(_settings()).ask("prompt")


@responses.activate
def test_ask_raises_when_response_has_no_text() -> None:
    responses.add(responses.POST, f"{BASE_URL}/session", json={"id": "session-1"})
    responses.add(
        responses.POST,
        f"{BASE_URL}/session/session-1/message",
        json={"parts": [{"type": "tool"}]},
    )

    with pytest.raises(ExternalServiceError, match="returned no text"):
        LLMClient(_settings()).ask("prompt")
