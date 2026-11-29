from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env.local"

REQUIRED_KEYS = (
    "OPENCODE_BASE_URL",
    "OPENCODE_PROVIDER_ID",
    "OPENCODE_MODEL_ID",
    "NEWSDATA_API_KEY",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "NUMBER_OF_NEWS_QUERIES"
)

@dataclass(frozen=True)
class Settings:
    opencode_base_url: str
    opencode_provider_id: str
    opencode_model_id: str
    newsdata_api_key: str
    supabase_url: str
    supabase_service_role_key: str
    number_of_queries:int


def load_settings() -> Settings:
    load_dotenv(dotenv_path=ENV_FILE, override=False)

    missing = [key for key in REQUIRED_KEYS if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Missing required environment variables in {ENV_FILE}: {', '.join(missing)}")

    return Settings(
        opencode_base_url=os.environ["OPENCODE_BASE_URL"].rstrip("/"),
        opencode_provider_id=os.environ["OPENCODE_PROVIDER_ID"],
        opencode_model_id=os.environ["OPENCODE_MODEL_ID"],
        newsdata_api_key=os.environ["NEWSDATA_API_KEY"],
        supabase_url=os.environ["SUPABASE_URL"],
        supabase_service_role_key=os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        number_of_queries=os.environ["NUMBER_OF_NEWS_QUERIES"],
    )