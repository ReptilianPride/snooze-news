from __future__ import annotations

import math

import pytest

from sector_ingest.domain.stats import daily_returns, mean, std_dev, z_score


def test_daily_returns() -> None:
    assert daily_returns([100.0, 110.0, 99.0]) == pytest.approx([0.1, -0.1])


def test_mean_and_std_dev() -> None:
    values = [1.0, 2.0, 3.0, 4.0]
    assert mean(values) == 2.5
    assert std_dev(values) == pytest.approx(math.sqrt(5 / 3))


def test_z_score() -> None:
    assert z_score(10.0, 5.0, 2.5) == 2.0
    assert z_score(10.0, 5.0, 0.0) == 0.0
