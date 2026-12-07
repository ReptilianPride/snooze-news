# Sector Ingestion Pipeline

Fetch sector ETF market data, investigate anomalies with an LLM workflow, and
persist sector briefings and news to Supabase.

## Setup

Requires Python 3.12+.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

Copy `.env.example` to `.env.local` and fill in real credentials. Never commit
`.env.local`.

## Usage

```bash
python -m sector_ingest
python -m sector_ingest XLK
python -m sector_ingest XLK --dry-run
```

`python ingest.py ...` remains available as a compatibility shim.

`--dry-run` runs the full investigation but skips all Supabase writes.

For iterating on individual prompts, see `tools/README.md`.

## Tests and quality checks

```bash
python -m pytest
python -m pytest --cov=sector_ingest --cov-report=term-missing
python -m ruff check .
python -m ruff format --check .
python -m mypy sector_ingest
```

Tests use `responses` and local fakes; they do not call live APIs.

## Architecture

```
sector_ingest/
  cli.py, config.py, errors.py, protocols.py, timeutil.py
  domain/    pure models, constants, statistics, anomaly detection
  clients/   Yahoo, newsdata.io, Opencode, shared HTTP retry logic
  pipeline/  LangGraph nodes, prompts, parsing, outcomes, runner
  storage/   pure row mapping and the Supabase gateway
```

Dependency direction points inward: `pipeline` composes `domain`, `clients`,
and `storage`; `domain` has no infrastructure imports. See `AGENTS.md` for the
full engineering rules.

## Known limitations

- The number of news queries returned by the LLM is not capped. A malformed
  response could trigger more paid Newsdata.io requests than intended. Adding a
  cap or validation is a separate behavioural change and should have its own
  approval and tests.
- Tests exercise the workflow with fakes and `responses`; they do not perform a
  live end-to-end ingest against Opencode, Newsdata.io, or Supabase.
