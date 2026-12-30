from datetime import date

import pytest

from vol_surface.domain.filters.arbitrage_bounds import ArbitrageBoundsFilter
from vol_surface.domain.filters.liquidity import LiquidityFilter
from vol_surface.domain.filters.spread import SpreadFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.pricing.bounds import american_price_bounds

MARKET = MarketInputs(100, 0.0)


def quote(
    bid: float, ask: float, volume: int = 100, open_interest: int = 100, strike: float = 100
) -> OptionQuote:
    contract = OptionContract(strike, 1, OptionType.CALL)
    return OptionQuote(contract, date(2030, 1, 18), bid, ask, volume, open_interest)


@pytest.mark.parametrize(
    ("candidate", "accepted"),
    [
        (quote(1, 1.1), True),
        (quote(0, 1.1), False),
        (quote(1, 0), False),
        (quote(1, 1.1, volume=9, open_interest=9), False),
        (quote(1, 1.1, volume=10, open_interest=0), True),
        (quote(1, 1.1, volume=0, open_interest=10), True),
    ],
)
def test_liquidity(candidate: OptionQuote, accepted: bool) -> None:
    assert LiquidityFilter(min_contracts=10).accepts(candidate, MARKET) is accepted


@pytest.mark.parametrize(
    ("bid", "ask", "accepted"), [(9, 11, True), (8, 12, False), (10, 10, True), (11, 9, False)]
)
def test_spread(bid: float, ask: float, accepted: bool) -> None:
    assert SpreadFilter(max_relative_spread=0.25).accepts(quote(bid, ask), MARKET) is accepted


@pytest.mark.parametrize(
    ("mid", "accepted"), [(0, False), (19.99, False), (20, True), (99, True), (100, False)]
)
def test_arbitrage_bounds(mid: float, accepted: bool) -> None:
    """With no rates or dividends, an 80 strike call must be worth between 20 and 100."""
    assert ArbitrageBoundsFilter().accepts(quote(mid, mid, strike=80), MARKET) is accepted


@pytest.mark.parametrize(("mid", "accepted"), [(49.99, False), (50, True), (149, True)])
def test_arbitrage_bounds_for_american_options(mid: float, accepted: bool) -> None:
    """Exercising a 150 strike put pays 50 now, but a European one can be worth about 43."""
    put = OptionQuote(OptionContract(150, 1, OptionType.PUT), date(2030, 1, 18), mid, mid, 100, 100)
    market = MarketInputs(100, 0.05)
    assert ArbitrageBoundsFilter(american_price_bounds).accepts(put, market) is accepted
    assert ArbitrageBoundsFilter().accepts(put, market) is (mid < 142)


def test_rounding_error_does_not_reject_the_exercise_value() -> None:
    market = MarketInputs(95.17, 0.0)
    assert market.spot - 80 > 15.17  # by about 0.000000000000002
    assert ArbitrageBoundsFilter().accepts(quote(15.17, 15.17, strike=80), market)
