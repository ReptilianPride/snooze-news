from __future__ import annotations

from datetime import datetime

from sector_ingest.timeutil import iso_z, parse_to_iso


def test_parse_to_iso_accepts_newsdata_and_iso_formats() -> None:
    assert parse_to_iso("2026-10-09 13:21:35") == "2026-10-09T13:21:35Z"
    assert parse_to_iso("2026-10-09T13:21:35Z") == "2026-10-09T13:21:35Z"
    assert parse_to_iso(None) is None


def test_parse_to_iso_returns_none_for_regex_shaped_invalid_date() -> None:
    assert parse_to_iso("2026-02-30 00:00:00") is None


def test_iso_z_treats_naive_datetime_as_utc() -> None:
    assert iso_z(datetime(2026, 10, 9, 13, 21, 35)) == "2026-10-09T13:21:35Z"
