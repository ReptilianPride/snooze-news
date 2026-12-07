# Engineering Standards

These rules apply to all future changes in this repository. Keep them specific
and enforce them through review.

## Approved Structure

```
sector_ingest/
  __init__.py, __main__.py
  cli.py              # argparse, config loading, exit codes
  config.py           # Settings dataclass and environment validation
  errors.py           # ConfigError, ExternalServiceError, LlmResponseError
  protocols.py        # typing-only collaborator protocols
  timeutil.py         # shared ISO-8601 helpers
  domain/             # pure logic and contracts; no infrastructure imports
    models.py, constants.py, stats.py, anomaly.py
  clients/            # external services; no pipeline/storage imports
    http.py, llm.py, news.py, market.py
  pipeline/           # application orchestration
    state.py, prompts.py, prompt_templates/, parsing.py, graph.py,
    outcomes.py, runner.py
  storage/            # persistence
    mapping.py, supabase.py
tests/
  domain/, clients/, pipeline/, storage/, test_cli.py, test_config.py
tools/
  prompt/             # editable prompt copies for tools/prompt_lab.py
  response/           # timestamped run folders (gitignored)
  prompt_lab.py, README.md
```

Do not add `src/` unless the package is published or consumed externally.
Do not add feature packages for the single existing workflow.

## Module Responsibilities and Dependency Rules

- `domain/` imports only the standard library and other `domain/` modules.
- `clients/` import `domain.models`, `errors`, `timeutil`, and `clients/http`.
- `pipeline/graph.py` depends on `protocols.py`, not concrete clients.
- `pipeline/runner.py` is the only composition root that builds concrete
  clients/store.
- `storage/` never imports `pipeline/` or `clients/`.
- `cli.py` is the only module that loads configuration and configures logging.
- No circular imports. If a change needs a cycle, redesign the boundary.

## Python Style

- `snake_case` functions, variables, modules; `PascalCase` classes;
  `UPPER_SNAKE_CASE` constants.
- Keep modules focused. Split a file only when it has two real
  responsibilities, not to hit a line count.
- Prefer functions for stateless logic. Use classes only for stateful/IO
  collaborators (`Settings`, `LLMClient`, `NewsDataClient`, `SupabaseStore`).
- Do not introduce repository interfaces, service layers, DI containers, or
  one-class-per-function abstractions.
- Use `Protocol` only for genuine collaborator seams, and keep them in
  `protocols.py`.
- No mutable default arguments. No new global mutable state.
- No magic numbers: put thresholds, statuses, and outcomes in
  `domain/constants.py`.

## Typing and Data Contracts

- Public functions and important internal contracts must have type hints.
- Use `TypedDict` for JSON-shaped payloads and `Literal` for closed sets such
  as `SectorOutcome` and `InvestigationStatus`.
- Keep external wire field names at the boundary. Internal camelCase keys are a
  known deferred migration; do not rename them piecemeal without adapters.
- Run `mypy`; do not add `# type: ignore` without a concrete reason.
- Keep `sector_ingest/py.typed` present.

## Docstrings and Comments

- Add docstrings to public modules, classes, and non-trivial functions.
- Explain *why* for non-obvious decisions. Do not narrate obvious code.
- Keep comments accurate; update them with the code.

## Error Handling

- Use `ConfigError` for configuration, `ExternalServiceError` for upstream
  services, and `LlmResponseError` for invalid model output.
- Never silently swallow errors. Expected per-sector failures may be converted
  to statuses, but they must be logged.
- Broad `except Exception` is allowed only at a defined boundary (graph node,
  investigation invocation, per-sector run loop, run finalisation). Add a brief
  comment explaining why.
- Do not log secrets, API keys, or full credentials.

## Logging and CLI Output

- Library code uses `logging`, not `print`.
- `runner.py` may use `print` for user-facing progress and the final summary.
- Configure logging once in `cli.py`.
- Keep log messages actionable and include the sector symbol where relevant.

## Testing

- Use pytest. Tests must not call live external APIs.
- Use `responses` for HTTP contract tests and fakes in `tests/fakes.py` for
  pipeline collaborators.
- Cover pure logic directly, boundaries with fakes, and important workflows
  end-to-end within the process.
- Add regression tests for every bug fix.
- Keep tests organised to mirror `sector_ingest/`.
- Target at least 85% overall coverage; higher for pure domain modules.
- Prompt iteration lives in `tools/`; its tests use fakes and must not call
  live APIs. Keep `tools/prompt/` copies in sync with the package templates
  unless a change is intentionally under evaluation.

## Dependencies and Configuration

- `pyproject.toml` is the source of truth for metadata, dependencies, and tool
  configuration. Use pip (the existing manager); do not add another manager.
- Do not upgrade dependencies or change the Python version without a reason.
- Keep environment variable names unchanged: `OPENCODE_BASE_URL`,
  `OPENCODE_PROVIDER_ID`, `OPENCODE_MODEL_ID`, `NEWSDATA_API_KEY`,
  `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `NUMBER_OF_NEWS_QUERIES`.
- Keep secrets in `.env.local` (gitignored). Use `.env.example` for templates.

## Required Checks

Run all of these before considering work complete:

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy sector_ingest
```

For behaviour changes, also run `python -m sector_ingest XLK --dry-run`.

## Change Discipline

- Preserve existing application behaviour unless a change is explicitly
  approved.
- Keep changes focused and incremental; verify after each module.
- Do not delete functionality without confirming it is unused.
- Prefer straightforward Python over clever abstractions.
