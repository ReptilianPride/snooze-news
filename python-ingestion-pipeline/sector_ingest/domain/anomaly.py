"""Anomaly detection for daily sector returns."""

from __future__ import annotations

from .constants import ANOMALY_THRESHOLD, BASELINE_WINDOW
from .models import AnomalyResult
from .stats import daily_returns, mean, std_dev, z_score


def compute_anomaly(closes: list[float]) -> AnomalyResult | None:
    """Compare the latest return against the preceding baseline window.

    Returns ``None`` when there is not enough history to establish a baseline.
    """
    returns = daily_returns(closes)

    if len(returns) < BASELINE_WINDOW:
        return None

    current_return = returns[-1]
    baseline = returns[-BASELINE_WINDOW:-1]

    baseline_mean = mean(baseline)
    baseline_std = std_dev(baseline)
    z = z_score(current_return, baseline_mean, baseline_std)

    return {
        "currentReturn": current_return,
        "baselineMean": baseline_mean,
        "baselineStd": baseline_std,
        "zScore": z,
        "isAnomaly": abs(z) >= ANOMALY_THRESHOLD,
    }
