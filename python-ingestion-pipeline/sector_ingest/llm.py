from __future__ import annotations

import requests

from .config import Settings


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.opencode_base_url
        self.provider_id = settings.opencode_provider_id
        self.model_id = settings.opencode_model_id
        self.session = requests.Session()

    def _create_session(self) -> str:
        response = self.session.post(f"{self.base_url}/session", timeout=60.0)
        if not response.ok:
            raise RuntimeError(
                f"Opencode: failed to create session ({response.status_code})"
            )
        data = response.json()
        session_id = data.get("id")
        if not session_id:
            raise RuntimeError("Opencode: session response did not include an id")
        return str(session_id)

    def ask(self, prompt: str) -> str:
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
            raise RuntimeError(
                f"Opencode: message failed ({response.status_code}): {body[:1000]}"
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
            raise RuntimeError(
                "Opencode returned no text. "
                f"info={data.get('info')} | part types={part_types}"
            )

        return text
