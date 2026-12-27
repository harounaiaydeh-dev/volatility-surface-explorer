"""Checks that calls get cheaper, and puts dearer, as the strike rises."""

from collections.abc import Sequence

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageCheck, ArbitrageViolation
from vol_surface.domain.arbitrage.pairs import by_expiry_and_type, profitable_pairs
from vol_surface.domain.option import OptionQuote, OptionType


class StrikeOrderCheck(ArbitrageCheck):
    """A call with a lower strike always pays at least as much, so it must not cost less.

    For puts it is the higher strike that pays more. If the better option can be
    bought for less than the worse one sells for, the difference is free money.

    Comparing the ask with the bid, not the mid prices, reports only trades that
    could really be made. Each option is reported once, against the cheapest
    option that beats it.
    """

    @property
    def problem(self) -> str:
        return "costs more than an option that always pays at least as much"

    def find(self, quotes: Sequence[OptionQuote]) -> list[ArbitrageViolation]:
        violations: list[ArbitrageViolation] = []
        for option_type, group in by_expiry_and_type(quotes):
            # Best payoff first, so everything already seen should cost at least as much.
            best_first = group if option_type is OptionType.CALL else group[::-1]
            violations.extend(profitable_pairs(best_first, offset=lambda strike: 0.0))
        return violations
