"""Application-level exception types.

These are intentionally few. They mark the boundaries where callers need to
distinguish expected operational failures from programming errors.
"""

from __future__ import annotations


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


class ExternalServiceError(RuntimeError):
    """Raised when an external service call fails.

    The message is provided by the caller to preserve user-facing wording.
    ``service`` identifies the upstream system for diagnostics.
    """

    def __init__(self, message: str, *, service: str | None = None) -> None:
        super().__init__(message)
        self.service = service


class LlmResponseError(ValueError):
    """Raised when a model response cannot be parsed into the expected shape."""
