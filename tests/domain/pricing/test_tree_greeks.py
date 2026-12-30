import math
from itertools import product

import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.tree_greeks import TreeGreeks

CALL, PUT = OptionType.CALL, OptionType.PUT
STEPS = 500
AMERICAN = TreeGreeks(BinomialTree(STEPS), STEPS)
EUROPEAN = TreeGreeks(BinomialTree(STEPS, early_exercise=False), STEPS)

# (strike, expiry, rate, dividend yield, volatility) with spot fixed at 100
CASES = list(product([80.0, 100.0, 125.0], [0.1, 2.0], [-0.01, 0.05], [0.0, 0.03], [0.1, 0.6]))


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(("k", "t", "r", "q", "vol"), CASES)
def test_without_early_exercise_they_match_black_scholes(
    k: float, t: float, r: float, q: float, vol: float, option_type: OptionType
) -> None:
    contract, market = OptionContract(k, t, option_type), MarketInputs(100, r, q)
    exact = BlackScholes().greeks(contract, market, vol)
    result = EUROPEAN.greeks(contract, market, vol)
    highest_gamma = 0.4 / (100 * vol * math.sqrt(t))
    assert result.delta == pytest.approx(exact.delta, abs=0.001)
    assert result.gamma == pytest.approx(exact.gamma, abs=0.01 * highest_gamma)
    # In the units that traders quote: per 1% of volatility or interest, and per day.
    assert result.vega / 100 == pytest.approx(exact.vega / 100, abs=0.01)
    assert result.theta / 365 == pytest.approx(exact.theta / 365, abs=0.0005)
    assert result.rho / 100 == pytest.approx(exact.rho / 100, abs=0.02)


def test_american_put_reacts_differently_from_a_european_one() -> None:
    """Close to being exercised, it moves with the stock and cares less about the rest."""
    put, market = OptionContract(120, 1, PUT), MarketInputs(100, 0.05)
    american, european = AMERICAN.greeks(put, market, 0.2), BlackScholes().greeks(put, market, 0.2)
    assert american.delta == pytest.approx(-0.909, abs=0.002)
    assert european.delta == pytest.approx(-0.713, abs=0.001)
    assert american.vega / 100 == pytest.approx(0.122, abs=0.003)
    assert american.rho / 100 == pytest.approx(-0.149, abs=0.004)
    assert american.theta < 0 < european.theta  # waiting never adds value to an American option


@pytest.mark.parametrize(
    ("option_type", "strike", "dividend_yield", "delta"), [(PUT, 180, 0.0, -1), (CALL, 40, 0.08, 1)]
)
def test_option_best_exercised_now_follows_the_stock_and_nothing_else(
    option_type: OptionType, strike: float, dividend_yield: float, delta: float
) -> None:
    contract = OptionContract(strike, 1, option_type)
    result = AMERICAN.greeks(contract, MarketInputs(100, 0.05, dividend_yield), 0.1)
    assert result.delta == pytest.approx(delta)
    assert (result.gamma, result.vega, result.rho) == pytest.approx((0, 0, 0), abs=1e-6)
    assert result.theta == 0


@pytest.mark.parametrize("bad", [0.0, -0.2, math.nan, math.inf])
def test_rejects_bad_volatility(bad: float) -> None:
    with pytest.raises(ValueError, match="volatility"):
        AMERICAN.greeks(OptionContract(100, 1, PUT), MarketInputs(100, 0.05), bad)


def test_handles_a_tiny_volatility_and_expiry() -> None:
    result = AMERICAN.greeks(OptionContract(100, 1e-4, PUT), MarketInputs(100, 0.05), 1e-3)
    assert -1 <= result.delta <= 0
    assert result.gamma >= 0
