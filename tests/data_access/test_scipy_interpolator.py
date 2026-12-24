import math

import numpy as np
import pytest

from vol_surface.data_access.scipy_interpolator import ScipyInterpolator
from vol_surface.domain.surface import VolatilityPoint, VolatilitySurface


def smile(years: float, volatilities: dict[float, float]) -> list[VolatilityPoint]:
    return [VolatilityPoint(k, years, volatility) for k, volatility in volatilities.items()]


def at(surface: VolatilitySurface, row: int, log_moneyness: float) -> float:
    column = int(np.argmin(np.abs(surface.log_moneyness - log_moneyness)))
    assert surface.log_moneyness[column] == pytest.approx(log_moneyness)
    return float(surface.volatilities[row, column])


def test_passes_through_the_points_in_any_order() -> None:
    near = {-0.2: 0.30, 0.0: 0.20, 0.2: 0.25}
    far = {-0.2: 0.26, 0.0: 0.22, 0.2: 0.24}
    surface = ScipyInterpolator(5, 3).interpolate((smile(2, far) + smile(0.5, near))[::-1])
    assert (surface.times_to_expiry[0], surface.times_to_expiry[-1]) == (0.5, 2)
    for k in near:
        assert at(surface, 0, k) == pytest.approx(near[k])
        assert at(surface, -1, k) == pytest.approx(far[k])


def test_total_variance_is_linear_between_expiries() -> None:
    points = smile(1, {-0.1: 0.2, 0.1: 0.2}) + smile(4, {-0.1: 0.3, 0.1: 0.3})
    surface = ScipyInterpolator(3, 3).interpolate(points)
    years = surface.times_to_expiry[1]
    assert years == pytest.approx(2.25)  # halfway in the square root of time
    share = (years - 1) / 3
    variance = (1 - share) * 0.2**2 * 1 + share * 0.3**2 * 4
    assert at(surface, 1, 0) == pytest.approx(math.sqrt(variance / years))


def test_leaves_gaps_instead_of_extrapolating() -> None:
    points = smile(1, {-0.1: 0.2, 0.0: 0.2, 0.1: 0.2}) + smile(2, {-0.4: 0.3, 0.0: 0.2, 0.4: 0.3})
    surface = ScipyInterpolator(9, 5).interpolate(points)
    assert np.isnan(at(surface, 0, -0.4))
    assert np.isnan(at(surface, 2, -0.4))
    assert at(surface, 0, 0) == pytest.approx(0.2)
    assert at(surface, -1, -0.4) == pytest.approx(0.3)


def test_smile_does_not_overshoot_its_points() -> None:
    jump = {-0.2: 0.2, -0.1: 0.2, 0.0: 0.5, 0.1: 0.5}
    surface = ScipyInterpolator().interpolate(smile(1, jump) + smile(2, jump))
    assert np.nanmin(surface.volatilities[0]) >= 0.2 - 1e-12
    assert np.nanmax(surface.volatilities[0]) <= 0.5 + 1e-12


@pytest.mark.parametrize(
    "points",
    [[], smile(1, {0.0: 0.2, 0.1: 0.2}), smile(1, {0.0: 0.2, 0.1: 0.2}) + smile(2, {0.0: 0.2})],
)
def test_rejects_too_few_points(points: list[VolatilityPoint]) -> None:
    with pytest.raises(ValueError, match="at least two"):
        ScipyInterpolator().interpolate(points)
