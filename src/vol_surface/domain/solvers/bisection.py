"""Bisection for implied volatility."""

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract
from vol_surface.domain.pricing.bounds import BoundsRule, price_bounds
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

    Relies on the price rising with volatility, so the root stays bracketed. `bounds`
    must suit the model: a model of American options needs the American bounds.
    """

    def __init__(
        self,
        model: PricingModel,
        tolerance: float = 1e-10,
        bounds: BoundsRule = price_bounds,
    ) -> None:
        if tolerance <= 0:
            raise ValueError(f"tolerance must be positive, got {tolerance}")
        self._model = model
        self._tolerance = tolerance
        self._bounds = bounds

    def solve(self, contract: OptionContract, market: MarketInputs, price: float) -> float:
        require_solvable(self._bounds(contract, market), price)

        def is_too_low(volatility: float) -> bool:
            try:
                return self._model.price(contract, market, volatility).value < price
            except (ArithmeticError, ValueError) as error:
                # Some models stop short of the highest volatilities tried here.
                raise ConvergenceError(f"no price at volatility {volatility}") from error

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
