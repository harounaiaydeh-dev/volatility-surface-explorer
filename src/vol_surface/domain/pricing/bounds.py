"""No-arbitrage bounds on European option prices."""

import math
from typing import NamedTuple

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType


class PriceBounds(NamedTuple):
    lower: float  # the price as volatility approaches zero
    upper: float  # the price as volatility grows without limit


def price_bounds(contract: OptionContract, market: MarketInputs) -> PriceBounds:
    spot_pv = market.spot * math.exp(-market.dividend_yield * contract.time_to_expiry)
    strike_pv = contract.strike * math.exp(-market.rate * contract.time_to_expiry)
    if contract.option_type is OptionType.CALL:
        return PriceBounds(max(spot_pv - strike_pv, 0.0), spot_pv)
    return PriceBounds(max(strike_pv - spot_pv, 0.0), strike_pv)
