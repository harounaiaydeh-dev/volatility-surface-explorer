"""No-arbitrage bounds on option prices."""

import math
from collections.abc import Callable
from typing import NamedTuple

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType


class PriceBounds(NamedTuple):
    lower: float  # the price as volatility approaches zero
    upper: float  # the price as volatility grows without limit


BoundsRule = Callable[[OptionContract, MarketInputs], PriceBounds]


def price_bounds(contract: OptionContract, market: MarketInputs) -> PriceBounds:
    """For European options, which cannot be exercised early."""
    spot_pv = market.spot * math.exp(-market.dividend_yield * contract.time_to_expiry)
    strike_pv = contract.strike * math.exp(-market.rate * contract.time_to_expiry)
    if contract.option_type is OptionType.CALL:
        return PriceBounds(max(spot_pv - strike_pv, 0.0), spot_pv)
    return PriceBounds(max(strike_pv - spot_pv, 0.0), strike_pv)


def american_price_bounds(contract: OptionContract, market: MarketInputs) -> PriceBounds:
    """For American options, which are worth at least what exercising them now pays.

    They are also worth at least as much as European ones, so both limits apply. That
    raises the upper bound above the spot or strike only if a rate or yield is negative.
    """
    european = price_bounds(contract, market)
    if contract.option_type is OptionType.CALL:
        exercise_value, most = market.spot - contract.strike, market.spot
    else:
        exercise_value, most = contract.strike - market.spot, contract.strike
    return PriceBounds(max(european.lower, exercise_value), max(european.upper, most))
