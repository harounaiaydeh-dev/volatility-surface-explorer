import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.bounds import american_price_bounds, price_bounds


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize("strike", [70.0, 100.0, 140.0])
def test_bounds_are_the_limits_of_the_price(strike: float, option_type: OptionType) -> None:
    contract = OptionContract(strike, 1.5, option_type)
    market = MarketInputs(100, 0.05, 0.02)
    lower, upper = price_bounds(contract, market)
    assert BlackScholes().price(contract, market, 1e-6).value == pytest.approx(lower, abs=1e-3)
    assert BlackScholes().price(contract, market, 50).value == pytest.approx(upper, abs=1e-9)


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize("strike", [70.0, 100.0, 140.0])
@pytest.mark.parametrize(("rate", "dividend_yield"), [(0.05, 0.02), (0.02, 0.05), (-0.01, 0.0)])
def test_american_bounds_are_the_limits_of_the_price(
    rate: float, dividend_yield: float, strike: float, option_type: OptionType
) -> None:
    contract = OptionContract(strike, 1.5, option_type)
    market = MarketInputs(100, rate, dividend_yield)
    lower, upper = american_price_bounds(contract, market)
    tree = BinomialTree()
    assert tree.price(contract, market, 1e-6).value == pytest.approx(lower, abs=1e-3)
    assert tree.price(contract, market, 12).value == pytest.approx(upper, rel=0.01)


def test_deep_american_put_is_worth_at_least_its_exercise_value() -> None:
    put, market = OptionContract(150, 1, OptionType.PUT), MarketInputs(100, 0.05)
    assert price_bounds(put, market).lower == pytest.approx(42.68, abs=0.01)
    assert american_price_bounds(put, market) == (50, 150)
