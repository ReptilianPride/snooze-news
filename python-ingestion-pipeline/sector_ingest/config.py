"""Environment-based configuration for the ingestion pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from .errors import ConfigError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env.local"

REQUIRED_KEYS = (
    "OPENCODE_BASE_URL",
    "OPENCODE_PROVIDER_ID",
    "OPENCODE_MODEL_ID",
    "NEWSDATA_API_KEY",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "NUMBER_OF_NEWS_QUERIES",
)


@dataclass(frozen=True)
class Settings:
    """Validated runtime configuration."""

    opencode_base_url: str
    opencode_provider_id: str
    opencode_model_id: str
    newsdata_api_key: str
    supabase_url: str
    supabase_service_role_key: str
    number_of_queries: int


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ConfigError(f"Missing required environment variable: {name}")
    return value


def _require_positive_int(name: str) -> int:
    raw = _require_env(name)
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"Environment variable {name} must be an integer, got {raw!r}") from exc
    if value <= 0:
        raise ConfigError(f"Environment variable {name} must be greater than zero, got {value}")
    return value


def load_settings(env_file: Path | None = None) -> Settings:
    """Load and validate settings from the environment."""
    load_dotenv(dotenv_path=env_file or ENV_FILE, override=False)

    missing = [key for key in REQUIRED_KEYS if not os.getenv(key)]
    if missing:
        raise ConfigError(
            f"Missing required environment variables in {env_file or ENV_FILE}: "
            f"{', '.join(missing)}"
        )

    return Settings(
        opencode_base_url=_require_env("OPENCODE_BASE_URL").rstrip("/"),
        opencode_provider_id=_require_env("OPENCODE_PROVIDER_ID"),
        opencode_model_id=_require_env("OPENCODE_MODEL_ID"),
        newsdata_api_key=_require_env("NEWSDATA_API_KEY"),
        supabase_url=_require_env("SUPABASE_URL"),
        supabase_service_role_key=_require_env("SUPABASE_SERVICE_ROLE_KEY"),
        number_of_queries=_require_positive_int("NUMBER_OF_NEWS_QUERIES"),
    )
