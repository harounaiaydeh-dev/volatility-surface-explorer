"""Finds profitable pairs of options. Shared by the checks that compare two strikes."""

from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import date

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageViolation
from vol_surface.domain.option import OptionQuote, OptionType

# Far below one cent, so it hides rounding error but no real profit.
_MIN_PROFIT = 1e-6


def by_expiry_and_type(
    quotes: Sequence[OptionQuote],
) -> Iterator[tuple[OptionType, list[OptionQuote]]]:
    """Quotes that can be compared, in order of strike. The earliest expiry comes first."""
    groups: defaultdict[tuple[date, OptionType], list[OptionQuote]] = defaultdict(list)
    for quote in quotes:
        groups[quote.expiry, quote.contract.option_type].append(quote)
    for expiry, option_type in sorted(groups, key=lambda key: (key[0], key[1].value)):
        group = groups[expiry, option_type]
        yield option_type, sorted(group, key=lambda quote: quote.contract.strike)


def profitable_pairs(
    quotes: Iterable[OptionQuote], offset: Callable[[float], float]
) -> Iterator[ArbitrageViolation]:
    """Compare each quote with the best one to buy among those before it.

    A pair is reported if selling the later option at its bid pays more than buying
    the earlier one at its ask, after adding `offset(strike)` to both prices.
    """
    best: OptionQuote | None = None
    best_cost = 0.0
    for quote in quotes:
        contract = quote.contract
        if best is not None:
            profit = quote.bid + offset(contract.strike) - best_cost
            if profit > _MIN_PROFIT:
                yield ArbitrageViolation(
                    expiry=quote.expiry,
                    option_type=contract.option_type,
                    buy_strike=best.contract.strike,
                    sell_strike=contract.strike,
                    profit=profit,
                )
        cost = quote.ask + offset(contract.strike)
        # An ask of zero means nobody is selling, not that the option is free.
        if quote.ask > 0 and (best is None or cost < best_cost):
            best, best_cost = quote, cost
