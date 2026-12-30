"""What one expiry's volatilities say about where the price is heading."""

import math
from collections.abc import Sequence
from itertools import pairwise

from vol_surface.domain.surface import VolatilityPoint


def at_the_money_volatility(smile: Sequence[VolatilityPoint]) -> float | None:
    """The volatility at the forward price, on a straight line between the nearest strikes.

    `smile` must be in order of strike. None if its strikes are all on one side of the
    forward price, because going beyond them would be a guess.
    """
    for left, right in pairwise(smile):
        if left.log_moneyness <= 0 <= right.log_moneyness:
            weight = -left.log_moneyness / (right.log_moneyness - left.log_moneyness)
            return left.volatility + weight * (right.volatility - left.volatility)
    return None


def expected_range(forward: float, volatility: float, years: float) -> tuple[float, float]:
    """The prices one standard deviation either side of the middle, in Black-Scholes.

    The price ends up between them about 68% of the time, if the volatility is right.
    """
    deviation = volatility * math.sqrt(years)
    middle = forward * math.exp(-(deviation**2) / 2)
    return middle * math.exp(-deviation), middle * math.exp(deviation)
