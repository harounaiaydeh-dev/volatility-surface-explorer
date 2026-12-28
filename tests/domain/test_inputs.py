import math

import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType

NOT_POSITIVE = [0.0, -1.0, math.nan, math.inf]


@pytest.mark.parametrize("bad", NOT_POSITIVE)
def test_contract_rejects_bad_strike(bad: float) -> None:
    with pytest.raises(ValueError, match="strike"):
        OptionContract(bad, 1.0, OptionType.CALL)


@pytest.mark.parametrize("bad", NOT_POSITIVE)
def test_contract_rejects_bad_expiry(bad: float) -> None:
    with pytest.raises(ValueError, match="time to expiry"):
        OptionContract(100.0, bad, OptionType.CALL)


@pytest.mark.parametrize("bad", NOT_POSITIVE)
def test_market_rejects_bad_spot(bad: float) -> None:
    with pytest.raises(ValueError, match="spot"):
        MarketInputs(spot=bad, rate=0.05)


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_market_rejects_non_finite_rates(bad: float) -> None:
    with pytest.raises(ValueError, match="rate"):
        MarketInputs(spot=100.0, rate=bad)
    with pytest.raises(ValueError, match="dividend yield"):
        MarketInputs(spot=100.0, rate=0.05, dividend_yield=bad)


def test_market_accepts_negative_rates() -> None:
    assert MarketInputs(spot=100.0, rate=-0.01).rate == -0.01


def test_forward_price_grows_at_the_rate_less_the_yield() -> None:
    market = MarketInputs(spot=100, rate=0.05, dividend_yield=0.02)
    assert market.forward(0) == 100
    assert market.forward(2) == pytest.approx(100 * math.exp(0.06))
