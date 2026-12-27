import math

import numpy as np
import pytest

from vol_surface.data_access.scipy_interpolator import ScipyInterpolator
from vol_surface.domain.arbitrage.calendar_spread import CalendarCheck, CalendarViolation
from vol_surface.domain.surface import VolatilityPoint, VolatilitySurface

GAP = math.nan


def find(years: list[float], volatilities: list[list[float]]) -> list[CalendarViolation]:
    """Each row of volatilities is one expiry, at log-moneyness 0, 0.1, 0.2 and so on."""
    moneyness = np.arange(len(volatilities[0])) / 10
    return CalendarCheck().find(
        VolatilitySurface(moneyness, np.array(years), np.array(volatilities))
    )


def test_later_expiry_with_less_total_variance() -> None:
    """At 0.1 the variance falls from 0.4^2 * 0.5 = 0.08 to 0.2^2 * 1 = 0.04."""
    assert find([0.5, 1], [[0.2, 0.4], [0.2, 0.2]]) == [
        CalendarViolation(
            log_moneyness=0.1,
            near_years=0.5,
            far_years=1,
            near_volatility=0.4,
            far_volatility=0.2,
        )
    ]


def test_volatility_may_fall_if_variance_does_not() -> None:
    """The variance still rises, from 0.3^2 * 0.5 = 0.045 to 0.25^2 * 1 = 0.0625."""
    assert not find([0.5, 1], [[0.3], [0.25]])


def test_constant_volatility_is_fine() -> None:
    assert not find([0.1, 0.5, 1, 2], [[0.2, 0.3]] * 4)


@pytest.mark.parametrize(("far_volatility", "count"), [(0.1995, 0), (0.198, 1)])
def test_small_falls_are_ignored(far_volatility: float, count: int) -> None:
    """The expiries are almost equal, so the variances fall by about 0.5% and 2%."""
    assert len(find([1, 1.0001], [[0.2], [far_volatility]])) == count


def test_each_stretch_is_reported_once_at_its_worst_point() -> None:
    dip = [[0.4, 0.4], [0.2, 0.15], [0.2, 0.2], [0.4, 0.4], [0.1, 0.2]]
    violations = find([1, 1.5, 2, 3, 4], dip)
    assert [(v.log_moneyness, v.near_years, v.far_years) for v in violations] == [
        (0.1, 1, 1.5),
        (0, 3, 4),
    ]


def test_compares_across_a_gap() -> None:
    (violation,) = find([0.5, 0.75, 1], [[0.4], [GAP], [0.2]])
    assert (violation.near_years, violation.far_years) == (0.5, 1)


def test_gaps_alone_are_not_violations() -> None:
    assert not find([0.5, 1, 2], [[GAP, 0.2], [GAP, 0.2], [GAP, GAP]])


def test_finds_a_violation_on_an_interpolated_surface() -> None:
    """The expiry at 0.5 years holds more variance than the one at 1 year."""
    volatilities = {0.25: 0.2, 0.5: 0.4, 1.0: 0.2, 2.0: 0.3}
    points = [
        VolatilityPoint(k, years, volatility)
        for years, volatility in volatilities.items()
        for k in (-0.2, 0.0, 0.2)
    ]
    (violation,) = CalendarCheck().find(ScipyInterpolator().interpolate(points))
    assert violation.near_years == pytest.approx(0.5, abs=0.03)
    assert violation.far_years == pytest.approx(1, abs=0.03)


@pytest.mark.parametrize("bad", [-0.1, 1])
def test_rejects_a_tolerance_that_makes_no_sense(bad: float) -> None:
    with pytest.raises(ValueError, match="tolerance"):
        CalendarCheck(bad)
