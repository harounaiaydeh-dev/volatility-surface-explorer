import math
from itertools import product

import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.bounds import price_bounds

CALL, PUT = OptionType.CALL, OptionType.PUT
MARKET = MarketInputs(100, 0.05)
AMERICAN = BinomialTree()
EUROPEAN = BinomialTree(early_exercise=False)

# (strike, expiry, rate, dividend yield, volatility) with spot fixed at 100
CASES = list(product([80.0, 100.0, 125.0], [0.1, 2.0], [-0.01, 0.05], [0.0, 0.03], [0.1, 0.6]))


def price(
    model: BinomialTree, contract: OptionContract, market: MarketInputs, volatility: float
) -> float:
    return model.price(contract, market, volatility).value


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(("k", "t", "r", "q", "vol"), CASES)
def test_without_early_exercise_it_matches_black_scholes(
    k: float, t: float, r: float, q: float, vol: float, option_type: OptionType
) -> None:
    contract, market = OptionContract(k, t, option_type), MarketInputs(100, r, q)
    exact = BlackScholes().price(contract, market, vol).value
    # The error of a tree grows with how far the price can move.
    assert price(EUROPEAN, contract, market, vol) == pytest.approx(
        exact, abs=0.03 * vol * math.sqrt(t)
    )


def test_known_american_put() -> None:
    result = AMERICAN.price(OptionContract(100, 1, PUT), MARKET, 0.2)
    assert result.value == pytest.approx(6.09, abs=0.005)
    assert result.standard_error is None


def test_long_put_approaches_the_one_that_never_expires() -> None:
    """A put with no expiry has an exact price, found without a tree."""
    gamma = 2 * 0.05 / 0.2**2
    exercise_below = 100 * gamma / (1 + gamma)
    exact = (100 - exercise_below) * (100 / exercise_below) ** -gamma
    long_put = OptionContract(100, 100, PUT)
    assert price(BinomialTree(steps=4_000), long_put, MARKET, 0.2) == pytest.approx(exact, abs=0.02)


@pytest.mark.parametrize("strike", [80.0, 100.0, 125.0])
def test_exercising_a_call_early_is_worthless_without_dividends(strike: float) -> None:
    call = OptionContract(strike, 1, CALL)
    assert price(AMERICAN, call, MARKET, 0.2) == pytest.approx(
        price(EUROPEAN, call, MARKET, 0.2), abs=1e-9
    )


def test_dividends_make_exercising_a_call_early_worthwhile() -> None:
    call, market = OptionContract(80, 1, CALL), MarketInputs(100, 0.05, 0.10)
    assert price(AMERICAN, call, market, 0.2) > price(EUROPEAN, call, market, 0.2) + 0.5


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(("k", "t", "r", "q", "vol"), CASES)
def test_the_right_to_exercise_early_never_costs_value(
    k: float, t: float, r: float, q: float, vol: float, option_type: OptionType
) -> None:
    contract, market = OptionContract(k, t, option_type), MarketInputs(100, r, q)
    american = price(AMERICAN, contract, market, vol)
    exercised_now = 100 - k if option_type is CALL else k - 100
    assert american >= price(EUROPEAN, contract, market, vol) - 1e-9
    assert american >= exercised_now - 1e-9


def test_deep_put_is_worth_exercising_today() -> None:
    assert price(AMERICAN, OptionContract(150, 1, PUT), MARKET, 0.2) == pytest.approx(50)


@pytest.mark.parametrize("model", [AMERICAN, EUROPEAN])
def test_price_settles_with_more_steps(model: BinomialTree) -> None:
    def settled(steps: int) -> float:
        tree = BinomialTree(steps, early_exercise=model is AMERICAN)
        return price(tree, OptionContract(100, 1, PUT), MARKET, 0.2)

    best = settled(4_000)
    errors = [abs(settled(steps) - best) for steps in (10, 100, 1_000)]
    assert errors[0] > errors[1] > errors[2]
    assert errors[2] < 0.002


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize("strike", [80.0, 125.0])
@pytest.mark.parametrize("volatility", [1e-6, 1e-3])
def test_almost_no_volatility(volatility: float, strike: float, option_type: OptionType) -> None:
    """The usual tree breaks here, because its chance of an up move leaves 0 to 1."""
    contract = OptionContract(strike, 1, option_type)
    lowest = price_bounds(contract, MARKET).lower
    assert price(EUROPEAN, contract, MARKET, volatility) == pytest.approx(lowest, abs=1e-6)


@pytest.mark.parametrize(("volatility", "years"), [(5, 1), (31, 1), (35, 1), (44, 1), (6, 30)])
def test_huge_volatility_stays_within_what_the_option_can_pay(
    volatility: float, years: float
) -> None:
    call, put = OptionContract(100, years, CALL), OptionContract(100, years, PUT)
    assert 90 < price(AMERICAN, call, MARKET, volatility) <= 100 + 1e-6
    assert 90 < price(AMERICAN, put, MARKET, volatility) <= 100 + 1e-6


def test_one_step_by_hand() -> None:
    """Up is worth 0 and down 100 - 100 * down, each about half as likely as not."""
    up, down = math.exp(0.03 + 0.2), math.exp(0.03 - 0.2)
    chance = (math.exp(0.05) - down) / (up - down)
    expected = math.exp(-0.05) * (1 - chance) * (100 - 100 * down)
    model = BinomialTree(steps=1, early_exercise=False)
    assert price(model, OptionContract(100, 1, PUT), MARKET, 0.2) == pytest.approx(expected)


def test_rejects_too_few_steps() -> None:
    with pytest.raises(ValueError, match="steps"):
        BinomialTree(steps=0)


@pytest.mark.parametrize("bad", [0.0, -0.2, math.nan, math.inf])
def test_rejects_bad_volatility(bad: float) -> None:
    with pytest.raises(ValueError, match="volatility"):
        AMERICAN.price(OptionContract(100, 1, CALL), MARKET, bad)


@pytest.mark.parametrize("too_high", [50.0, 1e200])
def test_rejects_volatility_the_steps_cannot_follow(too_high: float) -> None:
    with pytest.raises(ValueError, match="steps"):
        AMERICAN.price(OptionContract(100, 1, CALL), MARKET, too_high)
