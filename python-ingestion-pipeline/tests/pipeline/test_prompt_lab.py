from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.fakes import FakeLLM
from tools.prompt_lab import (
    COMMAND_ALIASES,
    DEFAULT_SCENARIO,
    TEMPLATE_FILES,
    apply_overrides,
    build_prompt,
    parse_response,
    resolve_command,
    run_once,
)


def test_command_aliases_resolve() -> None:
    assert resolve_command("investigate") == "investigation_plan"
    assert resolve_command("news") == "news_query"
    assert resolve_command("evidence") == "evidence_validation"
    assert resolve_command("explain") == "final_explanation"


def test_canonical_names_resolve() -> None:
    for canonical in TEMPLATE_FILES:
        assert resolve_command(canonical) == canonical


def test_unknown_command_raises() -> None:
    with pytest.raises(ValueError, match="Unknown command"):
        resolve_command("nope")


@pytest.mark.parametrize("command", sorted(COMMAND_ALIASES))
def test_build_prompt_renders_every_command(command: str) -> None:
    prompt = build_prompt(
        resolve_command(command),
        DEFAULT_SCENARIO,
        today="2026-12-07",
        number_of_queries=2,
    )

    assert prompt
    assert "$" not in prompt


def test_build_prompt_reads_custom_prompt_dir(tmp_path: Path) -> None:
    template = tmp_path / TEMPLATE_FILES["investigation_plan"]
    template.write_text("CUSTOM $sector / $symbol", encoding="utf-8")

    prompt = build_prompt("investigation_plan", DEFAULT_SCENARIO, prompt_dir=tmp_path)

    assert prompt == "CUSTOM Industrials / XLI"


def test_apply_overrides_parses_json_values() -> None:
    scenario = apply_overrides(
        {"zScore": 1.0},
        ["zScore=3.5", "sector=Utilities", 'investigationPlan=["a", "b"]'],
    )

    assert scenario["zScore"] == 3.5
    assert scenario["sector"] == "Utilities"
    assert scenario["investigationPlan"] == ["a", "b"]


def test_apply_overrides_rejects_missing_separator() -> None:
    with pytest.raises(ValueError, match="expected KEY=VALUE"):
        apply_overrides({}, ["zScore"])


def test_parse_response_dispatches_to_plan_parser() -> None:
    assert parse_response("investigation_plan", '["a", "b"]', DEFAULT_SCENARIO) == ["a", "b"]
    assert parse_response("news_query", '["a"]', DEFAULT_SCENARIO) == ["a"]


def test_parse_response_dispatches_to_evidence_parser() -> None:
    raw = json.dumps(
        [
            {
                "url": "https://example.com/a",
                "relevance": 0.9,
                "sectorRelevance": True,
                "reason": "why",
            }
        ]
    )

    parsed = parse_response("evidence_validation", raw, DEFAULT_SCENARIO)

    assert parsed[0]["url"] == "https://example.com/a"


def test_parse_response_dispatches_to_final_parser() -> None:
    raw = json.dumps(
        {
            "headline": "Headline",
            "summary": "Summary",
            "stories": [{"url": "https://example.com/a", "summary": "One"}],
        }
    )

    parsed = parse_response("final_explanation", raw, DEFAULT_SCENARIO)

    assert parsed["headline"] == "Headline"


def _single_run_dir(base: Path, name: str) -> Path:
    run_dirs = list(base.glob(f"*_{name}"))
    assert len(run_dirs) == 1
    return run_dirs[0]


def test_run_once_writes_artifacts(tmp_path: Path) -> None:
    result = run_once(
        "investigation_plan",
        DEFAULT_SCENARIO,
        FakeLLM(),
        out_dir=tmp_path,
        model="test-model",
    )

    run_dir = _single_run_dir(tmp_path, "investigation_plan")
    assert result["run_dir"] == str(run_dir)
    assert result["model"] == "test-model"
    assert result["parse"]["ok"] is True
    assert (run_dir / "prompt.txt").exists()
    assert (run_dir / "response.txt").exists()
    parsed = json.loads((run_dir / "parsed.json").read_text(encoding="utf-8"))
    assert parsed["model"] == "test-model"
    assert parsed["ok"] is True


class _BadLLM:
    def ask(self, prompt: str) -> str:
        return "not json"


def test_run_once_reports_parse_failure(tmp_path: Path) -> None:
    result = run_once(
        "investigation_plan",
        DEFAULT_SCENARIO,
        _BadLLM(),
        out_dir=tmp_path,
        model="test-model",
    )

    run_dir = _single_run_dir(tmp_path, "investigation_plan")
    assert result["parse"]["ok"] is False
    assert (run_dir / "response.txt").exists()
    parsed = json.loads((run_dir / "parsed.json").read_text(encoding="utf-8"))
    assert parsed["model"] == "test-model"
    assert parsed["ok"] is False


def test_run_once_render_only_skips_llm(tmp_path: Path) -> None:
    result = run_once(
        "investigation_plan",
        DEFAULT_SCENARIO,
        None,
        out_dir=tmp_path,
        render_only=True,
    )

    run_dir = _single_run_dir(tmp_path, "investigation_plan")
    assert result["parse"] is None
    assert (run_dir / "prompt.txt").exists()
    assert not (run_dir / "response.txt").exists()


def test_run_once_creates_a_new_folder_per_run(tmp_path: Path) -> None:
    run_once("investigation_plan", DEFAULT_SCENARIO, FakeLLM(), out_dir=tmp_path)
    run_once("investigation_plan", DEFAULT_SCENARIO, FakeLLM(), out_dir=tmp_path)

    assert len(list(tmp_path.glob("*_investigation_plan*"))) == 2


def test_run_once_run_name_controls_folder(tmp_path: Path) -> None:
    run_once(
        "investigation_plan",
        DEFAULT_SCENARIO,
        FakeLLM(),
        out_dir=tmp_path,
        run_name="baseline",
    )

    assert (tmp_path / "baseline" / "response.txt").exists()


def test_run_once_latest_pointer(tmp_path: Path) -> None:
    result = run_once(
        "investigation_plan",
        DEFAULT_SCENARIO,
        FakeLLM(),
        out_dir=tmp_path,
        latest=True,
    )

    pointer = tmp_path / "latest_investigation_plan.txt"
    assert pointer.read_text(encoding="utf-8").strip() == result["run_dir"]
