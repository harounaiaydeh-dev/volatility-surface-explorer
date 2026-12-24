"""Combines a fast solver with a reliable one."""

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract
from vol_surface.domain.solvers.volatility_solver import ConvergenceError, VolatilitySolver


class FallbackSolver(VolatilitySolver):
    """Tries `primary`, then `secondary` if it does not converge.

    NoSolutionError is passed straight on, since no solver could do better.
    """

    def __init__(self, primary: VolatilitySolver, secondary: VolatilitySolver) -> None:
        self._primary = primary
        self._secondary = secondary

    def solve(self, contract: OptionContract, market: MarketInputs, price: float) -> float:
        try:
            return self._primary.solve(contract, market, price)
        except ConvergenceError:
            return self._secondary.solve(contract, market, price)
