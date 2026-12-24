"""How other use cases solve for implied volatility."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.solve_implied_vol.input_data import SolveImpliedVolInputData
from vol_surface.use_cases.solve_implied_vol.output_data import SolveImpliedVolOutputData


class SolveImpliedVolInputBoundary(ABC):
    """Returns its result instead of presenting it, because no screen calls it directly."""

    @abstractmethod
    def execute(self, input_data: SolveImpliedVolInputData) -> SolveImpliedVolOutputData: ...
