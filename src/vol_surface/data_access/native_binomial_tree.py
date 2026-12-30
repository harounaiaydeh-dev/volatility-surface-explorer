"""Prices options with the optional C++ package."""

import vol_native

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import PriceEstimate, PricingModel


class NativeBinomialTree(PricingModel):
    """The C++ version of `BinomialTree`. Gives the same prices, only faster.

    Importing this module raises ImportError if `vol_native` is not installed.
    """

    def __init__(self, steps: int = 500, early_exercise: bool = True) -> None:
        if steps < 1:
            raise ValueError(f"steps must be at least 1, got {steps}")
        self._steps = steps
        self._early_exercise = early_exercise

    def price(
        self, contract: OptionContract, market: MarketInputs, volatility: float
    ) -> PriceEstimate:
        value = vol_native.binomial_price(
            spot=market.spot,
            strike=contract.strike,
            years=contract.time_to_expiry,
            rate=market.rate,
            dividend_yield=market.dividend_yield,
            volatility=volatility,
            is_call=contract.option_type is OptionType.CALL,
            steps=self._steps,
            early_exercise=self._early_exercise,
        )
        return PriceEstimate(float(value))
