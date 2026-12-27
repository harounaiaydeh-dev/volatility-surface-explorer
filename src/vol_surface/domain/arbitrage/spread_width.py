"""Checks that two prices never differ by more than their strikes do."""

from collections.abc import Sequence

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageCheck, ArbitrageViolation
from vol_surface.domain.arbitrage.pairs import by_expiry_and_type, profitable_pairs
from vol_surface.domain.option import OptionQuote, OptionType


class SpreadWidthCheck(ArbitrageCheck):
    """The better of two options can only pay more by the gap between their strikes.

    A 100 call never pays over 10 more than a 110 call. Selling the 100 and buying
    the 110 therefore costs at most 10 later, so taking in more than 10 now is a
    certain profit.

    The gap is not discounted, because an American option can be exercised at once
    and the 10 owed today. Interest earned until then only adds to the profit, as
    long as rates are not negative.
    """

    @property
    def problem(self) -> str:
        return "price gap is wider than the gap between the strikes"

    def find(self, quotes: Sequence[OptionQuote]) -> list[ArbitrageViolation]:
        violations: list[ArbitrageViolation] = []
        for option_type, group in by_expiry_and_type(quotes):
            # Worst payoff first, so each option is sold against a worse one. The
            # offsets of two strikes differ by the most the seller could owe.
            if option_type is OptionType.CALL:
                violations.extend(profitable_pairs(group[::-1], offset=lambda strike: strike))
            else:
                violations.extend(profitable_pairs(group, offset=lambda strike: -strike))
        return violations
