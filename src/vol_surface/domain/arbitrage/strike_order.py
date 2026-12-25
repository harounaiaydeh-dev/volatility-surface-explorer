"""Checks that calls get cheaper, and puts dearer, as the strike rises."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageCheck, ArbitrageViolation
from vol_surface.domain.option import OptionQuote, OptionType


class StrikeOrderCheck(ArbitrageCheck):
    """A call with a lower strike always pays at least as much, so it must not cost less.

    For puts it is the higher strike that pays more. If the better option can be
    bought for less than the worse one sells for, the difference is free money.

    Comparing the ask with the bid, not the mid prices, reports only trades that
    could really be made. Each option is reported once, against the cheapest
    option that beats it.
    """

    def find(self, quotes: Sequence[OptionQuote]) -> list[ArbitrageViolation]:
        groups: defaultdict[tuple[date, OptionType], list[OptionQuote]] = defaultdict(list)
        for quote in quotes:
            groups[quote.expiry, quote.contract.option_type].append(quote)

        violations: list[ArbitrageViolation] = []
        for (expiry, option_type), group in sorted(
            groups.items(), key=lambda item: (item[0][0], item[0][1].value)
        ):
            # Best payoff first, so everything already seen should cost at least as much.
            group.sort(
                key=lambda quote: quote.contract.strike, reverse=option_type is OptionType.PUT
            )
            cheapest: OptionQuote | None = None
            for quote in group:
                if cheapest is not None and quote.bid > cheapest.ask:
                    violations.append(
                        ArbitrageViolation(
                            expiry=expiry,
                            option_type=option_type,
                            buy_strike=cheapest.contract.strike,
                            sell_strike=quote.contract.strike,
                            profit=quote.bid - cheapest.ask,
                        )
                    )
                # An ask of zero means nobody is selling, not that the option is free.
                if quote.ask > 0 and (cheapest is None or quote.ask < cheapest.ask):
                    cheapest = quote
        return violations
