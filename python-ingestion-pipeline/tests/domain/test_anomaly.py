from __future__ import annotations

import pytest

from sector_ingest.domain.anomaly import compute_anomaly


def _closes_from_returns(returns: list[float], start: float = 100.0) -> list[float]:
    closes = [start]
    for item in returns:
        closes.append(closes[-1] * (1 + item))
    return closes


def test_returns_not_enough_history() -> None:
    assert compute_anomaly([100.0, 101.0]) is None


def test_zero_volatility_baseline() -> None:
    anomaly = compute_anomaly([100.0] * 32)
    assert anomaly is not None
    assert anomaly["zScore"] == 0.0
    assert anomaly["isAnomaly"] is False


def test_current_return_against_previous_thirty() -> None:
    baseline = [0.01, -0.01] * 15
    closes = _closes_from_returns([*baseline, 0.10])
    anomaly = compute_anomaly(closes)

    assert anomaly is not None
    assert anomaly["currentReturn"] == pytest.approx(0.10)
    assert anomaly["baselineMean"] == pytest.approx(0.0)
    assert anomaly["baselineStd"] > 0
    assert anomaly["isAnomaly"] is True
    assert abs(anomaly["zScore"]) > 1
