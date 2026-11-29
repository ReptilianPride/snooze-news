from __future__ import annotations

import math

def daily_returns(closes: list[float]) -> list[float]:
    return [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]

def mean(values: list[float]) -> float:
    return sum(values) / len(values)

def std_dev(values: list[float]) -> float:
    m = mean(values)
    variance = sum((value - m) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(variance)

def z_score(value: float, baseline_mean: float, baseline_std: float) -> float:
    if baseline_std == 0:
        return 0.0
    return (value - baseline_mean) / baseline_std