from datetime import date

import pytest

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageViolation
from vol_surface.domain.arbitrage.spread_width import SpreadWidthCheck
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.pricing.black_scholes import BlackScholes

CALL, PUT = OptionType.CALL, OptionType.PUT
JANUARY, JUNE = date(2030, 1, 18), date(2030, 6, 21)


def quote(
    strike: float, bid: float, ask: float, option_type: OptionType = CALL, expiry: date = JANUARY
) -> OptionQuote:
    return OptionQuote(OptionContract(strike, 1, option_type), expiry, bid, ask, 10, 10)


def find(*quotes: OptionQuote) -> list[ArbitrageViolation]:
    return SpreadWidthCheck().find(quotes)


def test_calls_further_apart_than_their_strikes() -> None:
    """Selling the 100 and buying the 110 brings in 12 and can cost at most 10."""
    assert find(quote(100, 15, 15.5), quote(110, 2.5, 3)) == [
        ArbitrageViolation(JANUARY, CALL, buy_strikes=(110,), sell_strike=100, profit=2)
    ]


def test_puts_further_apart_than_their_strikes() -> None:
    assert find(quote(100, 2.5, 3, PUT), quote(110, 15, 15.5, PUT)) == [
        ArbitrageViolation(JANUARY, PUT, buy_strikes=(100,), sell_strike=110, profit=2)
    ]


@pytest.mark.parametrize("bid", [5, 13])
def test_gap_up_to_the_strike_difference_is_fine(bid: float) -> None:
    assert not find(quote(100, bid, bid + 0.5), quote(110, 2.5, 3))


def test_rounding_error_is_not_a_profit() -> None:
    """Every pair here is exactly 10 apart, which decimals cannot always represent."""
    for cents in range(1, 500):
        ask = cents / 100
        bid = (cents + 1000) / 100
        assert not find(quote(100, bid, bid + 0.01), quote(110, 0, ask))


def test_only_prices_that_can_be_traded_count() -> None:
    """The mid prices are 11 apart, but only 9 is left after paying the ask."""
    assert not find(quote(100, 13, 15), quote(110, 2, 4))


def test_different_expiries_and_types_are_not_compared() -> None:
    assert not find(quote(100, 15, 15.5), quote(110, 2.5, 3, expiry=JUNE))
    assert not find(quote(100, 15, 15.5), quote(110, 2.5, 3, PUT))


def test_buys_the_strike_that_leaves_the_most_profit() -> None:
    quotes = quote(100, 20, 20.5), quote(105, 11.5, 12), quote(110, 2.5, 3)
    violations = [v for v in find(*quotes) if v.sell_strike == 100]
    assert [(v.buy_strikes, v.profit) for v in violations] == [((110,), 7)]


def test_option_nobody_is_selling_cannot_be_bought() -> None:
    assert not find(quote(100, 15, 15.5), quote(110, 0, 0))


@pytest.mark.parametrize("option_type", OptionType)
def test_model_prices_never_break_the_rule(option_type: OptionType) -> None:
    quotes = []
    for strike in range(50, 151, 5):
        contract = OptionContract(strike, 1, option_type)
        price = BlackScholes().price(contract, MarketInputs(100, 0.05, 0.02), 0.3).value
        quotes.append(quote(strike, price, price, option_type))
    assert not find(*quotes)
