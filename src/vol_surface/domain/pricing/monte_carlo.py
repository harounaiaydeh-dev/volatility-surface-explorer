"""Monte Carlo pricing of European options."""

import math

import numpy as np
from numpy.typing import NDArray

from vol_surface.domain.greeks import Greeks
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PriceEstimate, PricingModel
from vol_surface.domain.validation import require_positive


def _sign(contract: OptionContract) -> int:
    return 1 if contract.option_type is OptionType.CALL else -1


class MonteCarlo(PricingModel, GreeksCalculator):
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
        _, final_spots = self._simulate(contract, market, volatility)
        payoffs = np.maximum(_sign(contract) * (final_spots - contract.strike), 0.0)
        discount = math.exp(-market.rate * contract.time_to_expiry)
        return PriceEstimate(
            value=discount * float(payoffs.mean()),
            standard_error=discount * float(payoffs.std(ddof=1)) / math.sqrt(self._paths),
        )

    def greeks(self, contract: OptionContract, market: MarketInputs, volatility: float) -> Greeks:
        """Averages how much each path's payoff reacts, so one simulation gives every Greek.

        Pricing twice with slightly different inputs would mostly measure random noise.
        """
        z, final_spots = self._simulate(contract, market, volatility)
        t, spot, strike = contract.time_to_expiry, market.spot, contract.strike
        discount, sign = math.exp(-market.rate * t), _sign(contract)
        carry = market.rate - market.dividend_yield - 0.5 * volatility**2
        pays = sign * (final_spots - strike) > 0

        def average(values: NDArray[np.float64]) -> float:
            """Over all paths, counting those that pay nothing as zero, and discounted."""
            return sign * discount * float(np.where(pays, values, 0.0).mean())

        value = average(final_spots - strike)
        drift_and_noise = carry + volatility * z / (2 * math.sqrt(t))
        return Greeks(
            delta=average(final_spots / spot),
            # A payoff has no slope of its slope. This also uses how likely each path is.
            gamma=average(strike * z / (spot**2 * volatility * math.sqrt(t))),
            vega=average(final_spots * (math.sqrt(t) * z - volatility * t)),
            theta=market.rate * value - average(final_spots * drift_and_noise),
            rho=t * strike * average(np.ones_like(z)),
        )

    def _simulate(
        self, contract: OptionContract, market: MarketInputs, volatility: float
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """The random draws, and the price at expiry that each one leads to."""
        require_positive("volatility", volatility)
        t = contract.time_to_expiry
        z = np.random.default_rng(self._seed).standard_normal(self._paths)
        drift = (market.rate - market.dividend_yield - 0.5 * volatility**2) * t
        return z, market.spot * np.exp(drift + volatility * math.sqrt(t) * z)
