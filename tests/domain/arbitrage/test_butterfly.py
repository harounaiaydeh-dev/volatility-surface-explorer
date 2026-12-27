import random
from datetime import date
from itertools import combinations

import pytest

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageViolation
from vol_surface.domain.arbitrage.butterfly import ButterflyCheck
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
    return ButterflyCheck().find(quotes)


@pytest.mark.parametrize("option_type", OptionType)
def test_middle_strike_dearer_than_the_average_around_it(option_type: OptionType) -> None:
    """Half of each wing costs (10 + 4) / 2 = 7, and the middle sells for 8."""
    wings = quote(100, 9.5, 10, option_type), quote(110, 3.5, 4, option_type)
    assert find(*wings, quote(105, 8, 8.5, option_type)) == [
        ArbitrageViolation(JANUARY, option_type, buy_strikes=(100, 110), sell_strike=105, profit=1)
    ]


def test_closer_strike_gets_the_larger_share() -> None:
    """Strike 102 needs 80% of the 100 and 20% of the 110: 0.8 * 10 + 0.2 * 5 = 9."""
    (violation,) = find(quote(100, 9, 10), quote(102, 9.5, 9.9), quote(110, 4, 5))
    assert violation.profit == pytest.approx(0.5)


@pytest.mark.parametrize("bid", [6, 7])
def test_middle_up_to_the_average_is_fine(bid: float) -> None:
    assert not find(quote(100, 9.5, 10), quote(105, bid, bid + 0.5), quote(110, 3.5, 4))


def test_only_prices_that_can_be_traded_count() -> None:
    """The middle's mid price is above the average, but its bid is not."""
    assert not find(quote(100, 9.5, 10), quote(105, 6.5, 8.5), quote(110, 3.5, 4))


def test_needs_a_strike_on_each_side() -> None:
    assert not find(quote(100, 9, 9.5))
    assert not find(quote(100, 9, 9.5), quote(105, 50, 51))


def test_different_expiries_and_types_are_not_compared() -> None:
    low, middle = quote(100, 9.5, 10), quote(105, 8, 8.5)
    assert not find(low, middle, quote(110, 3.5, 4, expiry=JUNE))
    assert not find(low, middle, quote(110, 3.5, 4, PUT))


def test_option_nobody_is_selling_cannot_be_bought() -> None:
    assert not find(quote(100, 9.5, 10), quote(105, 8, 8.5), quote(110, 0, 0))


def test_repeated_strike_uses_the_cheaper_quote() -> None:
    quotes = quote(100, 9.5, 12), quote(100, 9.5, 10), quote(105, 8, 8.5), quote(110, 3.5, 4)
    assert [v.profit for v in find(*quotes)] == [1]


def test_finds_the_same_trades_as_trying_every_pair() -> None:
    generator = random.Random(1)
    found = 0
    for _ in range(200):
        quotes = []
        for strike in generator.sample(range(80, 121), 12):
            bid = generator.randint(1, 2000) / 100
            quotes.append(quote(strike, bid, bid + generator.randint(1, 300) / 100))
        expected = {}
        for middle in quotes:
            strike = middle.contract.strike
            costs = [
                a.ask + (b.ask - a.ask) * (strike - a.contract.strike) / width
                for a, b in combinations(sorted(quotes, key=lambda q: q.contract.strike), 2)
                if a.contract.strike < strike < b.contract.strike
                and (width := b.contract.strike - a.contract.strike)
            ]
            if costs and middle.bid - min(costs) > 1e-6:
                expected[strike] = pytest.approx(middle.bid - min(costs))
        assert {v.sell_strike: v.profit for v in find(*quotes)} == expected
        found += len(expected)
    assert found > 200


@pytest.mark.parametrize("option_type", OptionType)
def test_model_prices_never_break_the_rule(option_type: OptionType) -> None:
    quotes = []
    for strike in (50, 60, 75, 80, 90, 95, 100, 101, 105, 120, 150):
        contract = OptionContract(strike, 1, option_type)
        price = BlackScholes().price(contract, MarketInputs(100, 0.05, 0.02), 0.3).value
        quotes.append(quote(strike, price, price, option_type))
    assert not find(*quotes)
