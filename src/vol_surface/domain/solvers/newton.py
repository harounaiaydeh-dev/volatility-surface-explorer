"""Newton's method for implied volatility."""

import math

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract
from vol_surface.domain.pricing.bounds import price_bounds
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PricingModel
from vol_surface.domain.solvers.volatility_solver import (
    ConvergenceError,
    VolatilitySolver,
    require_solvable,
)

# Below this the step (price error / vega) is dominated by rounding error.
_MIN_VEGA_PER_SPOT = 1e-8
_MIN_START = 1e-3


def _starting_volatility(contract: OptionContract, market: MarketInputs) -> float:
    """The volatility where vega peaks (Manaster and Koehler, 1982).

    The price curve bends one way below this point and the other way above it,
    so Newton steps from here approach the root without overshooting.
    """
    t = contract.time_to_expiry
    log_moneyness = (
        math.log(contract.strike / market.spot) - (market.rate - market.dividend_yield) * t
    )
    return max(math.sqrt(2 * abs(log_moneyness) / t), _MIN_START)


class NewtonSolver(VolatilitySolver):
    """Fast, but gives up with ConvergenceError when vega is close to zero.

    For European options only, since it starts from where their vega peaks.
    """

    def __init__(
        self,
        model: PricingModel,
        greeks: GreeksCalculator,
        tolerance: float = 1e-10,
        max_iterations: int = 50,
    ) -> None:
        self._model = model
        self._greeks = greeks
        self._tolerance = tolerance
        self._max_iterations = max_iterations

    def solve(self, contract: OptionContract, market: MarketInputs, price: float) -> float:
        require_solvable(price_bounds(contract, market), price)
        volatility = _starting_volatility(contract, market)
        for _ in range(self._max_iterations):
            vega = self._greeks.greeks(contract, market, volatility).vega
            if vega < _MIN_VEGA_PER_SPOT * market.spot:
                raise ConvergenceError(f"vega is too small at volatility {volatility}")
            step = (self._model.price(contract, market, volatility).value - price) / vega
            volatility -= step
            if volatility <= 0:
                raise ConvergenceError("Newton's method stepped to a negative volatility")
            if abs(step) < self._tolerance:
                return volatility
        raise ConvergenceError(f"no convergence in {self._max_iterations} iterations")
