from __future__ import annotations

from typing import Any

from sector_ingest import cli
from sector_ingest.config import Settings
from sector_ingest.errors import ConfigError


def _settings() -> Settings:
    return Settings(
        opencode_base_url="http://localhost:4096",
        opencode_provider_id="opencode",
        opencode_model_id="model",
        newsdata_api_key="news-key",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-key",
        number_of_queries=2,
    )


def test_main_passes_normalised_arguments(monkeypatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(settings: Settings, **kwargs: Any) -> int:
        calls.append({"settings": settings, **kwargs})
        return 7

    monkeypatch.setattr(cli, "load_settings", _settings)
    monkeypatch.setattr(cli, "run_ingest", fake_run)

    result = cli.main(["xlk", "--dry-run", "--sleep", "0"])

    assert result == 7
    assert calls == [
        {
            "settings": _settings(),
            "only": "XLK",
            "dry_run": True,
            "sleep_seconds": 0.0,
        }
    ]


def test_main_returns_one_on_configuration_error(monkeypatch, capsys) -> None:
    def fail() -> Settings:
        raise ConfigError("bad config")

    monkeypatch.setattr(cli, "load_settings", fail)

    result = cli.main([])

    assert result == 1
    assert "Configuration error: bad config" in capsys.readouterr().err


def test_parser_defaults() -> None:
    args = cli.build_parser().parse_args([])

    assert args.symbol is None
    assert args.dry_run is False
    assert args.sleep == cli.DEFAULT_SLEEP_SECONDS


def test_main_returns_one_on_unexpected_config_failure(monkeypatch, capsys) -> None:
    def fail() -> Settings:
        raise OSError("cannot read env")

    monkeypatch.setattr(cli, "load_settings", fail)

    result = cli.main([])

    assert result == 1
    assert "Configuration error: cannot read env" in capsys.readouterr().err
