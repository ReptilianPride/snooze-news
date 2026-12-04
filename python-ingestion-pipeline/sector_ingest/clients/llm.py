"""Client for the Opencode HTTP API."""

from __future__ import annotations

import requests

from ..config import Settings
from ..errors import ExternalServiceError


class LLMClient:
    """Stateful client that creates an Opencode session per prompt."""

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.opencode_base_url
        self.provider_id = settings.opencode_provider_id
        self.model_id = settings.opencode_model_id
        self.session = requests.Session()

    def _create_session(self) -> str:
        response = self.session.post(f"{self.base_url}/session", timeout=60.0)
        if not response.ok:
            raise ExternalServiceError(
                f"Opencode: failed to create session ({response.status_code})",
                service="opencode",
            )
        data = response.json()
        session_id = data.get("id")
        if not session_id:
            raise ExternalServiceError(
                "Opencode: session response did not include an id",
                service="opencode",
            )
        return str(session_id)

    def ask(self, prompt: str) -> str:
        """Send ``prompt`` and return the concatenated text response."""
        session_id = self._create_session()

        response = self.session.post(
            f"{self.base_url}/session/{session_id}/message",
            json={
                "model": {
                    "providerID": self.provider_id,
                    "modelID": self.model_id,
                },
                "parts": [{"type": "text", "text": prompt}],
            },
            timeout=300.0,
        )

        if not response.ok:
            body = response.text or "<no body>"
            raise ExternalServiceError(
                f"Opencode: message failed ({response.status_code}): {body[:1000]}",
                service="opencode",
            )

        data = response.json()
        parts = data.get("parts") or []
        text = "\n".join(
            part.get("text", "")
            for part in parts
            if part.get("type") == "text" and part.get("text")
        ).strip()

        if not text:
            part_types = ",".join(str(part.get("type")) for part in parts)
            raise ExternalServiceError(
                f"Opencode returned no text. info={data.get('info')} | part types={part_types}",
                service="opencode",
            )

        return text
