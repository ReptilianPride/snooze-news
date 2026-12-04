#!/usr/bin/env python
"""Backward-compatible script entry point.

Prefer ``python -m sector_ingest``; this shim keeps the documented
``python ingest.py`` command working.
"""

from __future__ import annotations

from sector_ingest.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
