"""Greeks for a binomial tree, which only gives prices."""

import math
from dataclasses import replace

from vol_surface.domain.greeks import Greeks
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PricingModel
from vol_surface.domain.validation import require_positive

# How far to change volatility and the rate. A tree's price has small ripples as its points
# pass the strike, and with a smaller change the ripples would count for more.
_VOLATILITY_CHANGE = 0.01
_RATE_CHANGE = 0.01


class TreeGreeks(GreeksCalculator):
    """Changes one input at a time and sees how much the price moves."""

    def __init__(self, tree: PricingModel, steps: int) -> None:
        """`steps` must be the number of steps that `tree` uses."""
        self._tree = tree
        self._steps = steps

    def greeks(self, contract: OptionContract, market: MarketInputs, volatility: float) -> Greeks:
        require_positive("volatility", volatility)

        def price(new_market: MarketInputs = market, new_volatility: float = volatility) -> float:
            return self._tree.price(contract, new_market, new_volatility).value

        spot, value = market.spot, price()

        # Two of the tree's own moves put its points back in the same places, so there are
        # no ripples. With any other change, they can be larger than gamma itself.
        change = 2 * volatility * math.sqrt(contract.time_to_expiry / self._steps)
        higher, lower = spot * math.exp(change), spot * math.exp(-change)
        slope_above = (price(replace(market, spot=higher)) - value) / (higher - spot)
        slope_below = (value - price(replace(market, spot=lower))) / (spot - lower)
        gamma = (slope_above - slope_below) / ((higher - lower) / 2)
        # The two slopes are not equally far from the spot, so the nearer one counts for more.
        weight = (spot - lower) / (higher - lower)
        delta = weight * slope_above + (1 - weight) * slope_below

        vega_change = min(_VOLATILITY_CHANGE, volatility / 2)
        vega = (
            price(new_volatility=volatility + vega_change)
            - price(new_volatility=volatility - vega_change)
        ) / (2 * vega_change)
        rho = (
            price(replace(market, rate=market.rate + _RATE_CHANGE))
            - price(replace(market, rate=market.rate - _RATE_CHANGE))
        ) / (2 * _RATE_CHANGE)

        sign = 1 if contract.option_type is OptionType.CALL else -1
        exercise_value = max(sign * (spot - contract.strike), 0.0)
        if math.isclose(value, exercise_value, rel_tol=1e-9, abs_tol=1e-12 * spot):
            theta = 0.0  # worth what exercising it now pays, today and tomorrow
        else:
            # The Black-Scholes equation, which holds for as long as waiting is best.
            theta = (
                market.rate * value
                - (market.rate - market.dividend_yield) * spot * delta
                - volatility**2 * spot**2 * gamma / 2
            )
        return Greeks(delta, gamma, vega, theta, rho)
