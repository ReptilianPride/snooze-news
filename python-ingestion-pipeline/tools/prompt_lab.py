"""Interactive per-prompt lab for iterating on LLM prompt templates.

Each command renders one template from ``tools/prompt/``, calls the LLM, and
writes the raw response (plus the rendered prompt and parsed result) to a
timestamped folder under ``tools/response/`` so a single prompt can be studied
in isolation.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from string import Template
from typing import Any

from sector_ingest.clients.llm import LLMClient
from sector_ingest.config import load_settings
from sector_ingest.domain.constants import DEFAULT_NUMBER_OF_NEWS_QUERIES
from sector_ingest.pipeline.parsing import (
    parse_evidence,
    parse_final_explanation,
    parse_json_array,
)
from sector_ingest.pipeline.prompts import direction_word, numbered

TOOLS_DIR = Path(__file__).resolve().parent
PROMPT_DIR = TOOLS_DIR / "prompt"
RESPONSE_DIR = TOOLS_DIR / "response"
RUN_TIMESTAMP_FORMAT = "%Y%m%dT%H%M%SZ"

TEMPLATE_FILES = {
    "investigation_plan": "investigation_plan.txt",
    "news_query": "news_query.txt",
    "evidence_validation": "evidence_validation.txt",
    "final_explanation": "final_explanation.txt",
}

COMMAND_ALIASES = {
    "investigate": "investigation_plan",
    "news": "news_query",
    "evidence": "evidence_validation",
    "explain": "final_explanation",
}

DEFAULT_SCENARIO: dict[str, Any] = {
    "symbol": "XLI",
    "sector": "Industrials",
    "zScore": 2.1,
    "changePercent": 1.4,
    "number_of_queries": DEFAULT_NUMBER_OF_NEWS_QUERIES,
    "investigationPlan": [
        "Check recent industrial sector news",
        "Review manufacturing and PMI data",
        "Check tariff and trade policy updates",
    ],
    "news": [
        {
            "title": "Industrial tariffs announced",
            "url": "https://example.com/a",
            "source": "Example",
            "publishedAt": "2026-10-09 13:21:35",
            "snippet": "Tariff details",
        },
        {
            "title": "Manufacturing PMI edges higher",
            "url": "https://example.com/b",
            "source": "Example",
            "publishedAt": "2026-10-09 12:00:00",
            "snippet": "PMI rises for a second month",
        },
    ],
    "evidence": [
        {
            "title": "Industrial tariffs announced",
            "url": "https://example.com/a",
            "source": "Example",
            "publishedAt": "2026-10-09 13:21:35",
            "snippet": "Tariff details",
            "relevance": 0.92,
            "sectorRelevance": True,
            "reason": "Sector-wide policy news",
        }
    ],
}


def resolve_command(command: str) -> str:
    """Return the canonical prompt name for a command or alias."""
    name = COMMAND_ALIASES.get(command, command)
    if name not in TEMPLATE_FILES:
        raise ValueError(f"Unknown command: {command}")
    return name


def load_scenario(path: Path | None) -> dict[str, Any]:
    """Return default scenario values, optionally merged with ``path``."""
    scenario = copy.deepcopy(DEFAULT_SCENARIO)
    if path is not None:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("Scenario must be a JSON object")
        scenario.update(loaded)
    return scenario


def apply_overrides(scenario: dict[str, Any], overrides: list[str]) -> dict[str, Any]:
    """Apply ``KEY=VALUE`` overrides, parsing VALUE as JSON when possible."""
    for override in overrides:
        key, separator, raw_value = override.partition("=")
        key = key.strip()
        if not separator or not key:
            raise ValueError(f"Invalid override (expected KEY=VALUE): {override}")
        try:
            value: Any = json.loads(raw_value)
        except json.JSONDecodeError:
            value = raw_value
        scenario[key] = value
    return scenario


def _articles_list(news: list[dict[str, Any]]) -> str:
    return "\n\n".join(
        f"{index + 1}. Title: {article['title']}\n"
        f"   Source: {article['source']} | Published: {article['publishedAt']}\n"
        f"   Snippet: {article['snippet']}\n"
        f"   URL: {article['url']}"
        for index, article in enumerate(news)
    )


def _evidence_list(evidence: list[dict[str, Any]]) -> str:
    return "\n\n".join(
        f"{index + 1}. Title: {item['title']}\n"
        f"   URL: {item['url']}\n"
        f"   Relevance: {item['relevance']}\n"
        f"   Note: {item['reason']}"
        for index, item in enumerate(evidence)
    )


def build_prompt(
    name: str,
    scenario: dict[str, Any],
    *,
    today: str | None = None,
    number_of_queries: int | None = None,
    prompt_dir: Path | None = None,
) -> str:
    """Render the working template for ``name`` using ``scenario`` values."""
    directory = prompt_dir or PROMPT_DIR
    sector = scenario["sector"]
    symbol = scenario["symbol"]
    change_percent = float(scenario["changePercent"])
    z_score = float(scenario["zScore"])
    plan = numbered(list(scenario["investigationPlan"]))

    if name == "investigation_plan":
        values: dict[str, Any] = {
            "sector": sector,
            "symbol": symbol,
            "change_percent": f"{change_percent:.2f}",
            "z_score": f"{z_score:.2f}",
        }
    elif name == "news_query":
        queries = (
            number_of_queries
            if number_of_queries is not None
            else int(scenario.get("number_of_queries", DEFAULT_NUMBER_OF_NEWS_QUERIES))
        )
        values = {
            "today": today or datetime.now(UTC).strftime("%Y-%m-%d"),
            "sector": sector,
            "symbol": symbol,
            "direction": direction_word(change_percent),
            "change_percent": f"{abs(change_percent):.2f}",
            "plan": plan,
            "number_of_queries": queries,
        }
    elif name == "evidence_validation":
        values = {
            "sector": sector,
            "symbol": symbol,
            "direction": direction_word(change_percent),
            "change_percent": f"{abs(change_percent):.2f}",
            "plan": plan,
            "articles_list": _articles_list(list(scenario["news"])),
        }
    elif name == "final_explanation":
        values = {
            "sector": sector,
            "symbol": symbol,
            "direction": direction_word(change_percent),
            "change_percent": f"{abs(change_percent):.2f}",
            "z_score": f"{z_score:.2f}",
            "evidence_list": _evidence_list(list(scenario["evidence"])),
        }
    else:
        raise ValueError(f"Unknown prompt: {name}")

    template_path = directory / TEMPLATE_FILES[name]
    text = template_path.read_text(encoding="utf-8")
    return Template(text).substitute(**values).strip()


def parse_response(name: str, raw: str, scenario: dict[str, Any]) -> Any:
    """Parse and validate ``raw`` using the parser for ``name``."""
    if name in ("investigation_plan", "news_query"):
        return parse_json_array(raw)
    if name == "evidence_validation":
        return parse_evidence(raw, list(scenario["news"]))
    if name == "final_explanation":
        return parse_final_explanation(raw, list(scenario["evidence"]))
    raise ValueError(f"Unknown prompt: {name}")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_json(path: Path, payload: Any) -> None:
    _write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _new_run_dir(base_dir: Path, name: str, run_name: str | None = None) -> Path:
    """Create and return a unique folder for one run."""
    if run_name:
        folder = run_name
    else:
        stamp = datetime.now(UTC).strftime(RUN_TIMESTAMP_FORMAT)
        folder = f"{stamp}_{name}"

    candidate = base_dir / folder
    suffix = 1
    while candidate.exists():
        candidate = base_dir / f"{folder}-{suffix}"
        suffix += 1
    candidate.mkdir(parents=True, exist_ok=False)
    return candidate


def run_once(
    name: str,
    scenario: dict[str, Any],
    llm: LLMClient | None,
    *,
    out_dir: Path | None = None,
    today: str | None = None,
    number_of_queries: int | None = None,
    render_only: bool = False,
    run_name: str | None = None,
    latest: bool = False,
    model: str | None = None,
    prompt_dir: Path | None = None,
) -> dict[str, Any]:
    """Run one prompt and write its artifacts into a timestamped folder."""
    rendered = build_prompt(
        name,
        scenario,
        today=today,
        number_of_queries=number_of_queries,
        prompt_dir=prompt_dir,
    )
    base_dir = out_dir or RESPONSE_DIR
    run_dir = _new_run_dir(base_dir, name, run_name)
    prompt_path = run_dir / "prompt.txt"
    _write_text(prompt_path, rendered + "\n")

    if render_only:
        return {
            "name": name,
            "run_dir": str(run_dir),
            "rendered_prompt": rendered,
            "prompt_path": str(prompt_path),
            "parse": None,
        }

    if llm is None:
        raise ValueError("llm is required unless render_only is set")

    start = time.perf_counter()
    raw = llm.ask(rendered)
    latency_ms = int((time.perf_counter() - start) * 1000)

    response_path = run_dir / "response.txt"
    _write_text(response_path, raw + "\n")

    try:
        parsed = parse_response(name, raw, scenario)
        parse_result: dict[str, Any] = {"model": model, "ok": True, "result": parsed}
    except Exception as exc:  # noqa: BLE001 - parse failures are data to inspect
        parse_result = {"model": model, "ok": False, "error": f"{type(exc).__name__}: {exc}"}

    parsed_path = run_dir / "parsed.json"
    _write_json(parsed_path, parse_result)

    if latest:
        _write_text(base_dir / f"latest_{name}.txt", str(run_dir) + "\n")

    return {
        "name": name,
        "run_dir": str(run_dir),
        "model": model,
        "rendered_prompt": rendered,
        "raw_response": raw,
        "parse": parse_result,
        "latency_ms": latency_ms,
        "prompt_path": str(prompt_path),
        "response_path": str(response_path),
        "parsed_path": str(parsed_path),
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser for the prompt lab."""
    parser = argparse.ArgumentParser(
        prog="python -m tools.prompt_lab",
        description="Render one prompt, call the LLM, and save the response.",
    )
    parser.add_argument(
        "command",
        metavar="command",
        help=(
            "investigate, news, evidence, explain "
            "(or investigation_plan, news_query, evidence_validation, final_explanation)"
        ),
    )
    parser.add_argument(
        "--scenario",
        type=Path,
        help="JSON file with custom scenario values, merged over the defaults.",
    )
    parser.add_argument(
        "--set",
        dest="overrides",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Override a scenario value; VALUE may be JSON. Repeatable.",
    )
    parser.add_argument("--today", help="Pin today's date for news_query (YYYY-MM-DD).")
    parser.add_argument("--queries", type=int, help="Override number_of_queries for news_query.")
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="Print the rendered prompt without calling the LLM.",
    )
    parser.add_argument(
        "--run-name",
        help="Name the run folder; default is <timestamp>_<prompt>.",
    )
    parser.add_argument(
        "--latest",
        action="store_true",
        help="Write latest_<prompt>.txt pointing at the newest run folder.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="Base directory for run folders (default: tools/response).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the prompt lab and return a process exit code."""
    args = build_parser().parse_args(argv)

    try:
        name = resolve_command(args.command)
        scenario = apply_overrides(load_scenario(args.scenario), args.overrides)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    number_of_queries = (
        args.queries if args.queries is not None else scenario.get("number_of_queries")
    )

    if args.render_only:
        result = run_once(
            name,
            scenario,
            None,
            out_dir=args.out_dir,
            today=args.today,
            number_of_queries=number_of_queries,
            render_only=True,
            run_name=args.run_name,
        )
        print(result["rendered_prompt"])
        print(f"\nSaved prompt to: {result['prompt_path']}", file=sys.stderr)
        return 0

    try:
        settings = load_settings()
        llm = LLMClient(settings)
    except Exception as exc:  # noqa: BLE001 - configuration failures are fatal
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    result = run_once(
        name,
        scenario,
        llm,
        out_dir=args.out_dir,
        today=args.today,
        number_of_queries=number_of_queries,
        run_name=args.run_name,
        latest=args.latest,
        model=settings.opencode_model_id,
    )

    parse = result["parse"]
    print(f"Run dir:  {result['run_dir']}")
    print(f"Prompt:   {result['prompt_path']}")
    print(f"Response: {result['response_path']}")
    print(f"Parsed:   {result['parsed_path']}")
    if parse is not None and parse["ok"]:
        print(f"Parse: OK ({result['latency_ms']} ms)")
        return 0
    error = parse["error"] if parse is not None else "unknown error"
    print(f"Parse: FAILED - {error}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
