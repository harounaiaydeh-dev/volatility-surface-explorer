"""Binomial tree pricing, which can handle options that may be exercised early."""

import math

import numpy as np

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import PriceEstimate, PricingModel
from vol_surface.domain.validation import require_positive

# With a larger move than this, no chance between 0 and 1 gives the right average price.
_LARGEST_MOVE = 2.0


class BinomialTree(PricingModel):
    """Splits the time to expiry into steps, in which the price moves either up or down.

    The value at expiry is the payoff. Working backwards, the value at each earlier
    point is the discounted average of the two points that can follow it. An American
    option is worth more than that wherever exercising at once pays more than waiting.

    The drift is part of the up and down moves. The better known version leaves it
    out, and its chance of an up move leaves the range 0 to 1 at very low volatility.
    """

    def __init__(self, steps: int = 500, early_exercise: bool = True) -> None:
        if steps < 1:
            raise ValueError(f"steps must be at least 1, got {steps}")
        self._steps = steps
        self._early_exercise = early_exercise

    def price(
        self, contract: OptionContract, market: MarketInputs, volatility: float
    ) -> PriceEstimate:
        require_positive("volatility", volatility)
        step_time = contract.time_to_expiry / self._steps
        move = volatility * math.sqrt(step_time)
        if move >= _LARGEST_MOVE:
            raise ValueError(f"volatility {volatility} is too high for {self._steps} steps")
        drift = (market.rate - market.dividend_yield) * step_time - move**2 / 2

        # (e^((r - q)dt) - down) / (up - down). The drift cancels out, and expm1 keeps
        # its precision when the moves are tiny.
        up_chance = (math.expm1(move**2 / 2) - math.expm1(-move)) / (2 * math.sinh(move))
        discount = math.exp(-market.rate * step_time)
        up_weight, down_weight = discount * up_chance, discount * (1 - up_chance)

        ups = np.arange(self._steps + 1)
        spots = market.spot * np.exp(self._steps * (drift - move) + 2 * move * ups)
        sign = 1 if contract.option_type is OptionType.CALL else -1
        values = np.maximum(sign * (spots - contract.strike), 0.0)

        # Going back from the highest prices, not the lowest, which can be too small to store.
        undo_up = math.exp(-drift - move)
        for _ in range(self._steps):
            values = up_weight * values[1:] + down_weight * values[:-1]
            if self._early_exercise:
                spots = spots[1:] * undo_up  # one step earlier, with one up fewer
                values = np.maximum(values, sign * (spots - contract.strike))
        return PriceEstimate(float(values[0]))
