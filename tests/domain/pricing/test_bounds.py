import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.bounds import price_bounds


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize("strike", [70.0, 100.0, 140.0])
def test_bounds_are_the_limits_of_the_price(strike: float, option_type: OptionType) -> None:
    contract = OptionContract(strike, 1.5, option_type)
    market = MarketInputs(100, 0.05, 0.02)
    lower, upper = price_bounds(contract, market)
    assert BlackScholes().price(contract, market, 1e-6).value == pytest.approx(lower, abs=1e-3)
    assert BlackScholes().price(contract, market, 50).value == pytest.approx(upper, abs=1e-9)
