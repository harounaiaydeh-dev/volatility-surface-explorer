import math

import numpy as np
import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.monte_carlo import MonteCarlo

MARKET = MarketInputs(100, 0.05, 0.02)
AT_THE_MONEY = OptionContract(100, 1, OptionType.CALL)


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize("strike", [80.0, 100.0, 125.0])
def test_within_three_standard_errors_of_black_scholes(
    strike: float, option_type: OptionType
) -> None:
    contract = OptionContract(strike, 1, option_type)
    exact = BlackScholes().price(contract, MARKET, 0.2).value
    estimate = MonteCarlo(paths=200_000, seed=42).price(contract, MARKET, 0.2)

    assert estimate.standard_error is not None
    assert 0 < estimate.standard_error < 0.1
    assert abs(estimate.value - exact) < 3 * estimate.standard_error


def test_standard_error_describes_the_actual_spread() -> None:
    """Across many seeds, errors measured in standard errors should have mean 0 and spread 1."""
    exact = BlackScholes().price(AT_THE_MONEY, MARKET, 0.2).value
    scores = []
    for seed in range(400):
        estimate = MonteCarlo(paths=5_000, seed=seed).price(AT_THE_MONEY, MARKET, 0.2)
        assert estimate.standard_error is not None
        scores.append((estimate.value - exact) / estimate.standard_error)

    assert abs(np.mean(scores)) < 0.2
    assert 0.85 < np.std(scores) < 1.15


def test_same_seed_gives_same_price() -> None:
    model = MonteCarlo(paths=1_000, seed=7)
    first = model.price(AT_THE_MONEY, MARKET, 0.2)
    assert model.price(AT_THE_MONEY, MARKET, 0.2) == first
    assert MonteCarlo(paths=1_000, seed=8).price(AT_THE_MONEY, MARKET, 0.2) != first


def test_rejects_too_few_paths() -> None:
    with pytest.raises(ValueError, match="paths"):
        MonteCarlo(paths=1)


@pytest.mark.parametrize("bad", [0.0, -0.2, math.nan, math.inf])
def test_rejects_bad_volatility(bad: float) -> None:
    with pytest.raises(ValueError, match="volatility"):
        MonteCarlo(paths=10).price(AT_THE_MONEY, MARKET, bad)


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize("strike", [80.0, 100.0, 125.0])
def test_greeks_match_black_scholes(strike: float, option_type: OptionType) -> None:
    contract = OptionContract(strike, 1, option_type)
    exact = BlackScholes().greeks(contract, MARKET, 0.2)
    estimate = MonteCarlo(paths=1_000_000, seed=42).greeks(contract, MARKET, 0.2)

    # Each allowance is about four standard errors.
    assert estimate.delta == pytest.approx(exact.delta, abs=0.003)
    assert estimate.gamma == pytest.approx(exact.gamma, abs=0.00015)
    assert estimate.vega == pytest.approx(exact.vega, abs=0.4)
    assert estimate.theta == pytest.approx(exact.theta, abs=0.05)
    assert estimate.rho == pytest.approx(exact.rho, abs=0.25)


@pytest.mark.parametrize("bad", [0.0, -0.2, math.nan, math.inf])
def test_greeks_reject_bad_volatility(bad: float) -> None:
    with pytest.raises(ValueError, match="volatility"):
        MonteCarlo(paths=10).greeks(AT_THE_MONEY, MARKET, bad)
