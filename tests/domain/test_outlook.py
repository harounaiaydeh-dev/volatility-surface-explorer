import math

import numpy as np
import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.outlook import at_the_money_volatility, expected_range
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.surface import VolatilityPoint


def smile(*points: tuple[float, float]) -> list[VolatilityPoint]:
    return [VolatilityPoint(k, 0.5, volatility) for k, volatility in points]


def test_at_the_money_is_between_the_nearest_strikes() -> None:
    points = smile((-0.3, 0.9), (-0.1, 0.3), (0.3, 0.1), (0.5, 0.8))
    assert at_the_money_volatility(points) == pytest.approx(0.25)


def test_a_strike_at_the_forward_price_is_used_as_it_is() -> None:
    assert at_the_money_volatility(smile((-0.1, 0.3), (0, 0.2), (0.1, 0.5))) == pytest.approx(0.2)
    assert at_the_money_volatility(smile((0, 0.2), (0.1, 0.5))) == pytest.approx(0.2)


@pytest.mark.parametrize("points", [(), ((0.1, 0.2), (0.2, 0.3)), ((-0.2, 0.2), (-0.1, 0.3))])
def test_does_not_guess_beyond_the_strikes(points: tuple[tuple[float, float], ...]) -> None:
    assert at_the_money_volatility(smile(*points)) is None


def test_two_in_three_simulated_prices_end_in_the_range() -> None:
    forward, volatility, years = 105.0, 0.4, 2.0
    low, high = expected_range(forward, volatility, years)
    deviation = volatility * math.sqrt(years)
    draws = np.random.default_rng(1).standard_normal(200_000)
    prices = forward * np.exp(-(deviation**2) / 2 + deviation * draws)
    assert np.mean((prices > low) & (prices < high)) == pytest.approx(0.6827, abs=0.005)
    assert np.mean(prices < low) == pytest.approx(np.mean(prices > high), abs=0.005)


def test_range_agrees_with_black_scholes() -> None:
    """The slope of the call price over the strike is the discounted chance of ending above it."""
    market, volatility, years = MarketInputs(100, 0.05, 0.01), 0.3, 0.75
    low, high = expected_range(market.forward(years), volatility, years)

    def chance_above(strike: float) -> float:
        below, above = (
            BlackScholes()
            .price(OptionContract(strike + bump, years, OptionType.CALL), market, volatility)
            .value
            for bump in (-0.01, 0.01)
        )
        return (below - above) / 0.02 * math.exp(market.rate * years)

    assert chance_above(low) == pytest.approx(0.8413, abs=1e-3)
    assert chance_above(high) == pytest.approx(0.1587, abs=1e-3)
