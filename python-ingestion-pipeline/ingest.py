#!/usr/bin/env python
from __future__ import annotations

import argparse
import sys

from sector_ingest.config import load_settings
from sector_ingest.runner import DEFAULT_SLEEP_SECONDS, run_ingest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Populate sector briefings and news from market data."
    )
    parser.add_argument(
        "symbol",
        nargs="?",
        help="Optional sector ETF symbol to ingest, e.g. XLK",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run the investigation but skip all Supabase writes.",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=DEFAULT_SLEEP_SECONDS,
        help=f"Seconds to sleep between sectors (default: {DEFAULT_SLEEP_SECONDS}).",
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
    except Exception as exc:  # noqa: BLE001 - configuration errors are fatal
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    only = args.symbol.upper() if args.symbol else None
    return run_ingest(
        settings,
        only=only,
        dry_run=args.dry_run,
        sleep_seconds=args.sleep,
    )


if __name__ == "__main__":
    raise SystemExit(main())
