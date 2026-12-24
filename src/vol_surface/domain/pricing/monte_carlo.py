"""Monte Carlo pricing of European options."""

import math

import numpy as np

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import PriceEstimate, PricingModel
from vol_surface.domain.validation import require_positive


class MonteCarlo(PricingModel):
    """Simulates the price at expiry and discounts the average payoff.

    The payoff depends only on the final price, so each path is a single exact
    step and there is no time-discretisation error. With a `seed`, every call
    draws the same random numbers, so equal inputs give equal prices.
    """

    def __init__(self, paths: int = 100_000, seed: int | None = None) -> None:
        if paths < 2:
            raise ValueError(f"paths must be at least 2 to estimate an error, got {paths}")
        self._paths = paths
        self._seed = seed

    def price(
        self, contract: OptionContract, market: MarketInputs, volatility: float
    ) -> PriceEstimate:
        require_positive("volatility", volatility)
        t = contract.time_to_expiry
        z = np.random.default_rng(self._seed).standard_normal(self._paths)

        drift = (market.rate - market.dividend_yield - 0.5 * volatility**2) * t
        final_spot = market.spot * np.exp(drift + volatility * math.sqrt(t) * z)

        if contract.option_type is OptionType.CALL:
            payoff = np.maximum(final_spot - contract.strike, 0.0)
        else:
            payoff = np.maximum(contract.strike - final_spot, 0.0)

        discount = math.exp(-market.rate * t)
        return PriceEstimate(
            value=discount * float(payoff.mean()),
            standard_error=discount * float(payoff.std(ddof=1)) / math.sqrt(self._paths),
        )
