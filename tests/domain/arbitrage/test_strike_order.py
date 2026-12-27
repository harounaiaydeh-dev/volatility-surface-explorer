from datetime import date

import pytest

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageViolation
from vol_surface.domain.arbitrage.strike_order import StrikeOrderCheck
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
    return StrikeOrderCheck().find(quotes)


def test_call_dearer_than_one_with_a_lower_strike() -> None:
    assert find(quote(110, 7, 7.5), quote(100, 5, 5.5)) == [
        ArbitrageViolation(JANUARY, CALL, buy_strikes=(100,), sell_strike=110, profit=1.5)
    ]


def test_put_dearer_than_one_with_a_higher_strike() -> None:
    assert find(quote(100, 7, 7.5, PUT), quote(110, 5, 5.5, PUT)) == [
        ArbitrageViolation(JANUARY, PUT, buy_strikes=(110,), sell_strike=100, profit=1.5)
    ]


def test_normal_order_is_fine() -> None:
    assert not find(quote(100, 7, 7.5), quote(110, 5, 5.5))
    assert not find(quote(100, 5, 5.5, PUT), quote(110, 7, 7.5, PUT))


def test_overlapping_quotes_are_not_a_real_trade() -> None:
    """The mid prices are out of order, but buying at the ask leaves no profit."""
    assert not find(quote(100, 5, 6), quote(110, 5.5, 6.5))
    assert not find(quote(100, 5, 6), quote(110, 6, 6.5))


def test_different_expiries_and_types_are_not_compared() -> None:
    assert not find(quote(100, 5, 5.5), quote(110, 7, 7.5, expiry=JUNE))
    assert not find(quote(100, 5, 5.5), quote(110, 7, 7.5, PUT))


def test_strikes_need_not_be_neighbours() -> None:
    quotes = quote(100, 5, 5.5), quote(105, 5, 9), quote(110, 7, 7.5), quote(115, 6, 6.2)
    assert [(v.buy_strikes, v.sell_strike) for v in find(*quotes)] == [((100,), 110), ((100,), 115)]


def test_option_nobody_is_selling_cannot_be_bought() -> None:
    assert not find(quote(100, 0, 0), quote(110, 7, 7.5))


def test_results_are_in_order_of_expiry() -> None:
    later = quote(100, 5, 5.5, expiry=JUNE), quote(110, 7, 7.5, expiry=JUNE)
    sooner = quote(100, 5, 5.5), quote(110, 7, 7.5)
    assert [v.expiry for v in find(*later, *sooner)] == [JANUARY, JUNE]


@pytest.mark.parametrize("option_type", OptionType)
def test_model_prices_never_break_the_rule(option_type: OptionType) -> None:
    quotes = []
    for strike in range(50, 151, 5):
        contract = OptionContract(strike, 1, option_type)
        price = BlackScholes().price(contract, MarketInputs(100, 0.05, 0.02), 0.3).value
        quotes.append(quote(strike, price, price, option_type))
    assert not find(*quotes)
