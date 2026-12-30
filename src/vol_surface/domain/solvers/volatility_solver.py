"""Interface for implied volatility solvers, and the errors they share."""

from abc import ABC, abstractmethod

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract
from vol_surface.domain.pricing.bounds import PriceBounds
from vol_surface.domain.validation import require_finite

# How close to a bound, relative to the upper one, a price can be before rounding
# error in the price would decide the volatility.
_BOUND_MARGIN = 1e-12


class ImpliedVolatilityError(Exception):
    """No implied volatility could be found."""


class NoSolutionError(ImpliedVolatilityError):
    """The price is outside the no-arbitrage bounds, or too close to one to be reliable."""


class ConvergenceError(ImpliedVolatilityError):
    """A solution should exist, but this solver did not find it."""


class VolatilitySolver(ABC):
    @abstractmethod
    def solve(self, contract: OptionContract, market: MarketInputs, price: float) -> float:
        """Find the volatility at which the model price equals `price`.

        Raises NoSolutionError or ConvergenceError rather than return a guess,
        and ValueError if `price` is not finite.
        """


def require_solvable(bounds: PriceBounds, price: float) -> None:
    """Raise NoSolutionError unless `price` is strictly inside `bounds`.

    An American option worth exactly what exercising it pays is on the lower bound. Many
    volatilities give that same price, so there is no telling which one the market meant.
    """
    require_finite("price", price)
    lower, upper = bounds
    margin = _BOUND_MARGIN * upper
    # A lower bound of zero needs no margin: tiny prices above it are still precise.
    if price <= (lower + margin if lower > 0 else 0) or price >= upper - margin:
        raise NoSolutionError(f"price {price} is not inside the bounds ({lower}, {upper})")
