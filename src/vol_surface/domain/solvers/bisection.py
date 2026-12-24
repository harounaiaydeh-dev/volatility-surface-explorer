"""Bisection for implied volatility."""

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract
from vol_surface.domain.pricing.pricing_model import PricingModel
from vol_surface.domain.solvers.volatility_solver import (
    ConvergenceError,
    VolatilitySolver,
    require_solvable,
)

_MIN_VOLATILITY = 1e-6
_MAX_VOLATILITY = 128.0  # 12,800%


class BisectionSolver(VolatilitySolver):
    """Slower than Newton's method but reliable, and needs only prices, not vega.

    Relies on the price rising with volatility, so the root stays bracketed.
    """

    def __init__(self, model: PricingModel, tolerance: float = 1e-10) -> None:
        if tolerance <= 0:
            raise ValueError(f"tolerance must be positive, got {tolerance}")
        self._model = model
        self._tolerance = tolerance

    def solve(self, contract: OptionContract, market: MarketInputs, price: float) -> float:
        require_solvable(contract, market, price)

        def is_too_low(volatility: float) -> bool:
            return self._model.price(contract, market, volatility).value < price

        low, high = _MIN_VOLATILITY, 1.0
        if not is_too_low(low):
            raise ConvergenceError(f"the volatility is below {_MIN_VOLATILITY}")
        while is_too_low(high):
            low, high = high, high * 2
            if high > _MAX_VOLATILITY:
                raise ConvergenceError(f"the volatility is above {_MAX_VOLATILITY}")

        while high - low > self._tolerance:
            middle = (low + high) / 2
            if middle in (low, high):  # no floating-point number left between them
                break
            if is_too_low(middle):
                low = middle
            else:
                high = middle
        return (low + high) / 2
