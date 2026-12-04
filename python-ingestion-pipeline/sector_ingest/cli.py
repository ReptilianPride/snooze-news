"""Command-line entry point for the sector ingestion pipeline."""

from __future__ import annotations

import argparse
import logging
import sys

from .config import load_settings
from .pipeline.runner import DEFAULT_SLEEP_SECONDS, run_ingest


def configure_logging() -> None:
    """Configure library logging once at the CLI boundary."""
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )


def build_parser() -> argparse.ArgumentParser:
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
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, load configuration, and run ingestion."""
    configure_logging()
    args = build_parser().parse_args(argv)

    try:
        settings = load_settings()
    except Exception as exc:  # noqa: BLE001 - configuration failures are fatal
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    only = args.symbol.upper() if args.symbol else None
    return run_ingest(
        settings,
        only=only,
        dry_run=args.dry_run,
        sleep_seconds=args.sleep,
    )
