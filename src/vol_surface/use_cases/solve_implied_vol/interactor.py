"""Finds the volatility each quote's mid price implies."""

from vol_surface.domain.solvers.volatility_solver import (
    ConvergenceError,
    NoSolutionError,
    VolatilitySolver,
)
from vol_surface.use_cases.solve_implied_vol.input_boundary import SolveImpliedVolInputBoundary
from vol_surface.use_cases.solve_implied_vol.input_data import SolveImpliedVolInputData
from vol_surface.use_cases.solve_implied_vol.output_data import (
    SolvedQuote,
    SolveImpliedVolOutputData,
)


class SolveImpliedVolInteractor(SolveImpliedVolInputBoundary):
    """Quotes that cannot be solved are skipped and counted, never guessed."""

    def __init__(self, solver: VolatilitySolver) -> None:
        self._solver = solver

    def execute(self, input_data: SolveImpliedVolInputData) -> SolveImpliedVolOutputData:
        solved: list[SolvedQuote] = []
        without_solution = not_converged = 0
        for quote in input_data.quotes:
            try:
                volatility = self._solver.solve(quote.contract, input_data.market, quote.mid)
            except NoSolutionError:
                without_solution += 1
            except ConvergenceError:
                not_converged += 1
            else:
                solved.append(SolvedQuote(quote, volatility))
        return SolveImpliedVolOutputData(tuple(solved), without_solution, not_converged)
