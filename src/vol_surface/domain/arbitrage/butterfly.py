"""Checks that no price sits above the line between the prices on either side of it."""

from bisect import bisect_left
from collections.abc import Sequence

from vol_surface.domain.arbitrage.arbitrage_check import (
    MIN_PROFIT,
    ArbitrageCheck,
    ArbitrageViolation,
)
from vol_surface.domain.arbitrage.pairs import by_expiry_and_type
from vol_surface.domain.option import OptionQuote

Point = tuple[float, float]  # (strike, ask)


class ButterflyCheck(ArbitrageCheck):
    """A blend of a lower and a higher strike always pays at least as much as one between.

    Half a 100 call and half a 110 call never pay less than one 105 call. If the
    blend can be bought for less than the 105 sells for, the difference is free
    money. The closer strike gets the larger share, so strikes need not be evenly
    spaced.

    Each option is reported once, against the cheapest blend.
    """

    @property
    def problem(self) -> str:
        return "costs more than a blend of the strikes on either side"

    def find(self, quotes: Sequence[OptionQuote]) -> list[ArbitrageViolation]:
        violations: list[ArbitrageViolation] = []
        for option_type, group in by_expiry_and_type(quotes):
            hull = _lower_hull(group)
            hull_strikes = [strike for strike, _ in hull]
            for quote in group:
                strike = quote.contract.strike
                right = bisect_left(hull_strikes, strike)
                if right == 0 or right == len(hull) or hull_strikes[right] == strike:
                    continue  # no blend around this strike is cheaper than the option itself
                (low, low_ask), (high, high_ask) = hull[right - 1], hull[right]
                low_share = (high - strike) / (high - low)
                profit = quote.bid - (low_share * low_ask + (1 - low_share) * high_ask)
                if profit > MIN_PROFIT:
                    violations.append(
                        ArbitrageViolation(
                            expiry=quote.expiry,
                            option_type=option_type,
                            buy_strikes=(low, high),
                            sell_strike=strike,
                            profit=profit,
                        )
                    )
        return violations


def _lower_hull(quotes: Sequence[OptionQuote]) -> list[Point]:
    """The points a string would touch if pulled tight under the asks.

    Between two of them, the line is the cheapest blend for every strike it
    crosses. Finding it once avoids trying every pair of strikes for each option.
    """
    hull: list[Point] = []
    # An ask of zero means nobody is selling, not that the option is free.
    for point in sorted((quote.contract.strike, quote.ask) for quote in quotes if quote.ask > 0):
        if hull and hull[-1][0] == point[0]:  # same strike, and sorting put the cheaper one first
            continue
        while len(hull) >= 2 and not _is_below_line(hull[-2], hull[-1], point):
            hull.pop()
        hull.append(point)
    return hull


def _is_below_line(left: Point, middle: Point, right: Point) -> bool:
    """Whether `middle` is strictly below the straight line from `left` to `right`."""
    rise_to_middle = (middle[1] - left[1]) * (right[0] - left[0])
    rise_to_right = (right[1] - left[1]) * (middle[0] - left[0])
    return rise_to_middle < rise_to_right
