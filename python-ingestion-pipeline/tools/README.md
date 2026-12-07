# Prompt lab

Run one prompt at a time, inspect the exact input and the model's raw output,
then edit the prompt and rerun to compare.

## Commands

Each run writes a new folder under `tools/response/` named
`<timestamp>_<prompt>/`:

| Command | Prompt file it reads | Run folder |
|---|---|---|
| `investigate` | `tools/prompt/investigation_plan.txt` | `<timestamp>_investigation_plan/` |
| `news` | `tools/prompt/news_query.txt` | `<timestamp>_news_query/` |
| `evidence` | `tools/prompt/evidence_validation.txt` | `<timestamp>_evidence_validation/` |
| `explain` | `tools/prompt/final_explanation.txt` | `<timestamp>_final_explanation/` |

Canonical names (`investigation_plan`, `news_query`, `evidence_validation`,
`final_explanation`) also work.

Each run folder contains:

- `prompt.txt` - the exact rendered input
- `response.txt` - the model's raw response
- `parsed.json` - the parser result or error, plus the `model` that produced it

## Options

| Option | What it does |
|---|---|
| `--scenario PATH` | Load custom inputs from a JSON object, merged over the defaults. |
| `--set KEY=VALUE` | Override one input; `VALUE` may be JSON. Repeatable. |
| `--today YYYY-MM-DD` | Pin the date used by `news`. |
| `--queries N` | Override the query count used by `news`. |
| `--render-only` | Write only `prompt.txt`; do not call the LLM. |
| `--run-name NAME` | Name the run folder instead of `<timestamp>_<prompt>`. |
| `--latest` | Write `latest_<prompt>.txt` pointing at the newest run. |
| `--out-dir PATH` | Base directory for run folders (default `tools/response`). |

## Typical loop

```bash
python -m tools.prompt_lab investigate --render-only
python -m tools.prompt_lab investigate
# edit tools/prompt/investigation_plan.txt
python -m tools.prompt_lab investigate
```

Each run is kept in its own folder, so reruns never overwrite earlier output.
Live runs read `.env.local`.

Promote a prompt that works by copying it back to
`sector_ingest/pipeline/prompt_templates/`.
