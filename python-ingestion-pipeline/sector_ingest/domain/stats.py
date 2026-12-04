"""Small, dependency-free statistical helpers."""

from __future__ import annotations

import math


def daily_returns(closes: list[float]) -> list[float]:
    """Return simple period-over-period returns from a price series."""
    return [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]


def mean(values: list[float]) -> float:
    """Return the arithmetic mean of ``values``."""
    return sum(values) / len(values)


def std_dev(values: list[float]) -> float:
    """Return the sample standard deviation of ``values``."""
    average = mean(values)
    variance = sum((value - average) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(variance)


def z_score(value: float, baseline_mean: float, baseline_std: float) -> float:
    """Return how many standard deviations ``value`` is from the mean.

    A zero baseline standard deviation means there is no measurable variation,
    so the value is treated as a zero z-score rather than dividing by zero.
    """
    if baseline_std == 0:
        return 0.0
    return (value - baseline_mean) / baseline_std
