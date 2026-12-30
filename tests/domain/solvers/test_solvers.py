"""Contract tests every solver must pass, then tests of each solver's own behaviour."""

import math
from itertools import product

import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.bounds import american_price_bounds, price_bounds
from vol_surface.domain.pricing.monte_carlo import MonteCarlo
from vol_surface.domain.solvers.bisection import BisectionSolver
from vol_surface.domain.solvers.fallback import FallbackSolver
from vol_surface.domain.solvers.newton import NewtonSolver
from vol_surface.domain.solvers.volatility_solver import (
    ConvergenceError,
    NoSolutionError,
    VolatilitySolver,
)

CALL, PUT = OptionType.CALL, OptionType.PUT
MODEL = BlackScholes()
NEWTON = NewtonSolver(MODEL, MODEL)
BISECTION = BisectionSolver(MODEL)
FALLBACK = FallbackSolver(NEWTON, BISECTION)
MARKET = MarketInputs(100, 0.05, 0.02)
AT_THE_MONEY = OptionContract(100, 1, CALL)

# Far out of the money with little time left: the price is tiny and vega almost zero.
LOW_VEGA = OptionContract(150, 0.05, CALL)

every_solver = pytest.mark.parametrize(
    "solver", [NEWTON, BISECTION, FALLBACK], ids=["newton", "bisection", "fallback"]
)


def price(contract: OptionContract, volatility: float, market: MarketInputs = MARKET) -> float:
    return MODEL.price(contract, market, volatility).value


@every_solver
def test_known_value(solver: VolatilitySolver) -> None:
    market = MarketInputs(100, 0.05)
    assert solver.solve(AT_THE_MONEY, market, 10.450583572185565) == pytest.approx(0.2, abs=1e-9)


@every_solver
@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(
    ("strike", "volatility"), list(product([80.0, 100.0, 125.0], [0.15, 0.4, 1.0, 2.5]))
)
def test_round_trip(
    solver: VolatilitySolver, strike: float, volatility: float, option_type: OptionType
) -> None:
    contract = OptionContract(strike, 0.75, option_type)
    assert solver.solve(contract, MARKET, price(contract, volatility)) == pytest.approx(
        volatility, abs=1e-8
    )


@every_solver
@pytest.mark.parametrize(("strike", "option_type"), [(80, CALL), (125, CALL), (125, PUT)])
def test_price_outside_the_bounds_has_no_solution(
    solver: VolatilitySolver, strike: float, option_type: OptionType
) -> None:
    contract = OptionContract(strike, 1, option_type)
    lower, upper = price_bounds(contract, MARKET)
    for bad in (lower - 1, lower, upper, upper + 1):
        with pytest.raises(NoSolutionError):
            solver.solve(contract, MARKET, bad)


@every_solver
@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_rejects_non_finite_prices(solver: VolatilitySolver, bad: float) -> None:
    with pytest.raises(ValueError, match="price"):
        solver.solve(AT_THE_MONEY, MARKET, bad)


@every_solver
def test_price_lost_in_rounding_error_has_no_solution(solver: VolatilitySolver) -> None:
    """Deep in the money, many volatilities share one price, so any answer would be a guess."""
    contract = OptionContract(50, 0.1, CALL)
    assert price(contract, 0.1) == pytest.approx(price(contract, 0.2), abs=1e-13)
    with pytest.raises(NoSolutionError):
        solver.solve(contract, MARKET, price(contract, 0.2))


def test_low_vega_defeats_newton_but_not_the_fallback() -> None:
    target = price(LOW_VEGA, 0.2)
    with pytest.raises(ConvergenceError):
        NEWTON.solve(LOW_VEGA, MARKET, target)
    assert FALLBACK.solve(LOW_VEGA, MARKET, target) == pytest.approx(0.2, abs=1e-8)


def test_newton_reports_running_out_of_iterations() -> None:
    with pytest.raises(ConvergenceError, match="1 iterations"):
        NewtonSolver(MODEL, MODEL, max_iterations=1).solve(AT_THE_MONEY, MARKET, 20.0)


@pytest.mark.parametrize("volatility", [1e-7, 300.0])
def test_bisection_reports_volatility_outside_its_range(volatility: float) -> None:
    contract = OptionContract(100, 1e-4, CALL)
    market = MarketInputs(100, 0.0)
    with pytest.raises(ConvergenceError):
        BISECTION.solve(contract, market, price(contract, volatility, market))


def test_bisection_works_with_a_model_that_has_no_greeks() -> None:
    solver = BisectionSolver(MonteCarlo(paths=20_000, seed=1), tolerance=1e-6)
    assert solver.solve(AT_THE_MONEY, MARKET, price(AT_THE_MONEY, 0.3)) == pytest.approx(
        0.3, abs=0.02
    )


# --- American options

TREE = BinomialTree(steps=100)
AMERICAN = BisectionSolver(TREE, tolerance=1e-8, bounds=american_price_bounds)


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(
    ("strike", "volatility"), list(product([80.0, 100.0, 125.0], [0.3, 0.6, 2.5]))
)
def test_american_round_trip(strike: float, volatility: float, option_type: OptionType) -> None:
    contract = OptionContract(strike, 0.75, option_type)
    target = TREE.price(contract, MARKET, volatility).value
    assert AMERICAN.solve(contract, MARKET, target) == pytest.approx(volatility, abs=1e-7)


def test_ignoring_early_exercise_overstates_the_volatility() -> None:
    """The European model can only explain the extra value with more volatility."""
    put = OptionContract(100, 1, PUT)
    target = TREE.price(put, MARKET, 0.2).value
    assert AMERICAN.solve(put, MARKET, target) == pytest.approx(0.2, abs=1e-6)
    assert FALLBACK.solve(put, MARKET, target) > 0.205


def test_price_worth_only_its_exercise_value_has_no_single_volatility() -> None:
    put = OptionContract(150, 1, PUT)
    for volatility in (0.05, 0.1, 0.2):
        assert TREE.price(put, MARKET, volatility).value == pytest.approx(50)
    with pytest.raises(NoSolutionError):
        AMERICAN.solve(put, MARKET, 50)
    # A European put can be worth this little, so there it has an answer.
    assert BISECTION.solve(put, MARKET, 50) > 0.2


@pytest.mark.parametrize(("option_type", "bad"), [(PUT, 49.0), (PUT, 150.0), (CALL, 100.0)])
def test_american_price_outside_the_bounds_has_no_solution(
    option_type: OptionType, bad: float
) -> None:
    with pytest.raises(NoSolutionError):
        AMERICAN.solve(OptionContract(150, 1, option_type), MARKET, bad)


def test_bisection_reports_a_volatility_too_high_for_the_model() -> None:
    """The tree refuses such volatilities, which must not stop the other quotes."""
    with pytest.raises(ConvergenceError, match="no price"):
        AMERICAN.solve(OptionContract(100, 2, PUT), MARKET, 99.999)


class StubSolver(VolatilitySolver):
    def __init__(self, result: float | Exception) -> None:
        self.result = result
        self.calls = 0

    def solve(self, contract: OptionContract, market: MarketInputs, price: float) -> float:
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.mark.parametrize(
    ("primary", "expected", "secondary_calls"), [(0.1, 0.1, 0), (ConvergenceError(), 0.9, 1)]
)
def test_fallback_uses_the_second_solver_only_when_needed(
    primary: float | Exception, expected: float, secondary_calls: int
) -> None:
    secondary = StubSolver(0.9)
    solver = FallbackSolver(StubSolver(primary), secondary)
    assert solver.solve(AT_THE_MONEY, MARKET, 10) == expected
    assert secondary.calls == secondary_calls


def test_fallback_does_not_retry_when_there_is_no_solution() -> None:
    secondary = StubSolver(0.9)
    with pytest.raises(NoSolutionError):
        FallbackSolver(StubSolver(NoSolutionError()), secondary).solve(AT_THE_MONEY, MARKET, 10)
    assert secondary.calls == 0
