from __future__ import annotations

from .stats import daily_returns, mean, std_dev, z_score
from .types import AnomalyResult

ANOMALY_THRESHOLD = 1
BASELINE_WINDOW = 31

def compute_anomaly(closes: list[float]) -> AnomalyResult:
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
    