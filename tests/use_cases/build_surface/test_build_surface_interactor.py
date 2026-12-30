import math
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

import numpy as np

from vol_surface.domain.chain import OptionsChain
from vol_surface.domain.filters.liquidity import LiquidityFilter
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.solvers.bisection import BisectionSolver
from vol_surface.domain.surface import VolatilityPoint, VolatilitySurface
from vol_surface.use_cases import surface_builder as reasons
from vol_surface.use_cases.build_surface.input_data import BuildSurfaceInputData
from vol_surface.use_cases.build_surface.interactor import BuildSurfaceInteractor
from vol_surface.use_cases.build_surface.output_boundary import BuildSurfaceOutputBoundary
from vol_surface.use_cases.build_surface.output_data import (
    BuildSurfaceOutputData,
    QuoteUsage,
    SurfaceOutputData,
)
from vol_surface.use_cases.filtered_chain import FilteredChainLoader, LoadProblem
from vol_surface.use_cases.gateways import (
    LoadedChain,
    OptionsChainGateway,
    SurfaceInterpolator,
    UnknownTickerError,
)
from vol_surface.use_cases.solve_implied_vol.interactor import SolveImpliedVolInteractor
from vol_surface.use_cases.surface_builder import SurfaceBuilder

NOW = datetime(2030, 1, 2, 15, 0, tzinfo=UTC)
CALL, PUT = OptionType.CALL, OptionType.PUT


def quote(days: int, strike: float, option_type: OptionType, bid: float = 5) -> OptionQuote:
    contract = OptionContract(strike, days / 365, option_type)
    expiry = date(2030, 1, 2) + timedelta(days=days)
    return OptionQuote(contract, expiry, bid, bid + 0.1 if bid else 0, 50, 50)


def smile(days: int) -> list[OptionQuote]:
    """Listed out of order, to check that the interactor sorts by strike."""
    return [quote(days, 110, CALL), quote(days, 90, PUT), quote(days, 100, PUT)]


class FakeGateway(OptionsChainGateway):
    def __init__(self, quotes: list[OptionQuote]) -> None:
        self.quotes = tuple(quotes)

    def load(self, ticker: str) -> LoadedChain:
        if ticker != "ABC":
            raise UnknownTickerError
        # The rate is 5%, so the forward price is just above 100 and strike 100 uses the put.
        fetched_at = NOW - timedelta(hours=1)
        return LoadedChain(OptionsChain(ticker, 100, 0.0, fetched_at, self.quotes))


class FakeInterpolator(SurfaceInterpolator):
    def __init__(self) -> None:
        self.points: Sequence[VolatilityPoint] = ()

    def interpolate(self, points: Sequence[VolatilityPoint]) -> VolatilitySurface:
        self.points = points
        return VolatilitySurface(
            np.array([-0.1, 0.1]), np.array([0.5, 1.0]), np.array([[0.2, np.nan], [0.3, 0.4]])
        )


class FakePresenter(BuildSurfaceOutputBoundary):
    def __init__(self) -> None:
        self.calls: list[object] = []

    def present_success(self, output_data: BuildSurfaceOutputData) -> None:
        self.calls.append(output_data)

    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None:
        self.calls.append((ticker, problem))

    def present_too_little_data(self, ticker: str, usage: QuoteUsage) -> None:
        self.calls.append((ticker, usage))


def run(quotes: list[OptionQuote], ticker: str = "abc") -> tuple[object, FakeInterpolator]:
    presenter, interpolator = FakePresenter(), FakeInterpolator()
    BuildSurfaceInteractor(
        presenter=presenter,
        loader=FilteredChainLoader(FakeGateway(quotes), [LiquidityFilter()], rate=0.05),
        builder=SurfaceBuilder(
            SolveImpliedVolInteractor(BisectionSolver(BlackScholes())), interpolator
        ),
        clock=lambda: NOW,
    ).execute(BuildSurfaceInputData(ticker))
    assert len(presenter.calls) == 1
    return presenter.calls[0], interpolator


def test_builds_a_surface_and_smiles() -> None:
    result, interpolator = run(smile(200) + smile(100))
    assert isinstance(result, BuildSurfaceOutputData)
    assert (result.ticker, result.spot, result.rate) == ("ABC", 100, 0.05)
    assert result.age == timedelta(hours=1)
    assert result.usage == QuoteUsage(used=6, left_out={})
    assert result.surface == SurfaceOutputData(
        log_moneyness=(-0.1, 0.1),
        times_to_expiry=(0.5, 1.0),
        volatilities=((0.2, None), (0.3, 0.4)),
        forwards=(100 * math.exp(0.05 * 0.5), 100 * math.exp(0.05)),
    )
    assert [smile.expiry for smile in result.smiles] == [date(2030, 4, 12), date(2030, 7, 21)]
    assert all(smile.strikes == (90, 100, 110) for smile in result.smiles)
    assert result.smiles[0].time_to_expiry == 100 / 365
    assert result.smiles[0].forward == 100 * math.exp(0.05 * 100 / 365)

    point = interpolator.points[1]  # strike 100 on the first expiry
    assert abs(point.log_moneyness + 0.05 * 100 / 365) < 1e-12
    assert point.time_to_expiry == 100 / 365
    assert point.volatility == result.smiles[0].volatilities[1]


def test_each_expiry_has_an_outlook_if_strikes_surround_the_forward_price() -> None:
    above = [quote(300, strike, CALL) for strike in (110, 120, 130)]
    result, _ = run(smile(100) + smile(200) + above)
    assert isinstance(result, BuildSurfaceOutputData)
    first, second, third = result.smiles
    assert first.outlook is not None and second.outlook is not None
    # The forward price is between the strikes 100 and 110.
    assert min(first.volatilities[1:]) < first.outlook.volatility < max(first.volatilities[1:])
    assert first.outlook.low < first.forward < first.outlook.high
    assert third.outlook is None


def test_accounts_for_every_quote_left_out() -> None:
    bad = [
        quote(100, 95, PUT, bid=0),  # illiquid
        quote(100, 90, CALL),  # in the money
        quote(100, 110, PUT),  # in the money
        quote(3, 110, CALL),  # expiring
        quote(100, 90, PUT, bid=6),  # duplicate
        quote(100, 120, CALL, bid=500),  # no solution
        quote(300, 110, CALL),  # the only strike on its expiry
    ]
    result, _ = run(smile(100) + smile(200) + bad)
    assert isinstance(result, BuildSurfaceOutputData)
    assert result.usage == QuoteUsage(
        used=6,
        left_out={
            LiquidityFilter().reason: 1,
            reasons.IN_THE_MONEY: 2,
            reasons.EXPIRING: 1,
            reasons.DUPLICATE: 1,
            reasons.NO_SOLUTION: 1,
            reasons.SPARSE_EXPIRY: 1,
        },
    )


def test_one_good_expiry_is_too_little() -> None:
    result, interpolator = run([*smile(100), quote(200, 110, CALL)])
    assert result == ("ABC", QuoteUsage(used=3, left_out={reasons.SPARSE_EXPIRY: 1}))
    assert not interpolator.points


def test_reports_load_problems() -> None:
    assert run([], "nope")[0] == ("NOPE", LoadProblem.UNKNOWN_TICKER)
