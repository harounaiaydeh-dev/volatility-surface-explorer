from datetime import date

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.solvers.volatility_solver import (
    ConvergenceError,
    NoSolutionError,
    VolatilitySolver,
)
from vol_surface.use_cases.solve_implied_vol.input_data import SolveImpliedVolInputData
from vol_surface.use_cases.solve_implied_vol.interactor import SolveImpliedVolInteractor
from vol_surface.use_cases.solve_implied_vol.output_data import SolvedQuote


class FakeSolver(VolatilitySolver):
    def solve(self, contract: OptionContract, market: MarketInputs, price: float) -> float:
        if price == 1:
            raise NoSolutionError
        if price == 2:
            raise ConvergenceError
        return price / 100


def quote(mid: float) -> OptionQuote:
    contract = OptionContract(100, 1, OptionType.CALL)
    return OptionQuote(contract, date(2030, 1, 18), mid - 0.5, mid + 0.5, 1, 1)


def test_solves_from_the_mid_price_and_counts_what_it_skips() -> None:
    quotes = [quote(mid) for mid in (1, 20, 2, 1, 30)]
    output = SolveImpliedVolInteractor(FakeSolver()).execute(
        SolveImpliedVolInputData(MarketInputs(100, 0.05), quotes)
    )
    assert output.solved == (SolvedQuote(quotes[1], 0.2), SolvedQuote(quotes[4], 0.3))
    assert (output.without_solution, output.not_converged) == (2, 1)
