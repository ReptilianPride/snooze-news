from __future__ import annotations

from pathlib import Path

import pytest

from sector_ingest.config import REQUIRED_KEYS, load_settings
from sector_ingest.errors import ConfigError

BASE_ENV = {
    "OPENCODE_BASE_URL": "http://localhost:4096/",
    "OPENCODE_PROVIDER_ID": "opencode",
    "OPENCODE_MODEL_ID": "model",
    "NEWSDATA_API_KEY": "news-key",
    "SUPABASE_URL": "https://example.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": "service-key",
    "NUMBER_OF_NEWS_QUERIES": "2",
}


def _set_env(monkeypatch: pytest.MonkeyPatch, overrides: dict[str, str] | None = None) -> None:
    values = {**BASE_ENV, **(overrides or {})}
    for key in REQUIRED_KEYS:
        monkeypatch.setenv(key, values[key])


def test_load_settings_validates_and_coerces(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_env(monkeypatch)

    settings = load_settings(env_file=tmp_path / "missing.env")

    assert settings.opencode_base_url == "http://localhost:4096"
    assert settings.number_of_queries == 2


def test_load_settings_reports_missing_keys(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for key in REQUIRED_KEYS:
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(ConfigError, match="Missing required environment variables"):
        load_settings(env_file=tmp_path / "missing.env")


def test_load_settings_rejects_non_integer_queries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_env(monkeypatch, {"NUMBER_OF_NEWS_QUERIES": "two"})

    with pytest.raises(ConfigError, match="must be an integer"):
        load_settings(env_file=tmp_path / "missing.env")


def test_load_settings_rejects_non_positive_queries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_env(monkeypatch, {"NUMBER_OF_NEWS_QUERIES": "0"})

    with pytest.raises(ConfigError, match="greater than zero"):
        load_settings(env_file=tmp_path / "missing.env")
