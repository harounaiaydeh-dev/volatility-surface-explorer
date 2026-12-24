"""Builds a volatility surface from a ticker's options chain."""

import math
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date, datetime

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.surface import VolatilityPoint, VolatilitySurface
from vol_surface.use_cases.build_surface.input_boundary import BuildSurfaceInputBoundary
from vol_surface.use_cases.build_surface.input_data import BuildSurfaceInputData
from vol_surface.use_cases.build_surface.output_boundary import BuildSurfaceOutputBoundary
from vol_surface.use_cases.build_surface.output_data import (
    BuildSurfaceOutputData,
    QuoteUsage,
    SmileOutputData,
    SurfaceOutputData,
)
from vol_surface.use_cases.filtered_chain import ChainLoadError, FilteredChainLoader
from vol_surface.use_cases.gateways import SurfaceInterpolator
from vol_surface.use_cases.solve_implied_vol.input_boundary import SolveImpliedVolInputBoundary
from vol_surface.use_cases.solve_implied_vol.input_data import SolveImpliedVolInputData
from vol_surface.use_cases.solve_implied_vol.output_data import SolvedQuote

MIN_EXPIRIES = 2
MIN_STRIKES_PER_EXPIRY = 3
# In the last few days a one cent error in the price moves the volatility a lot.
MIN_YEARS_TO_EXPIRY = 7 / 365

IN_THE_MONEY = "in the money"
EXPIRING = "expiring within a week"
DUPLICATE = "repeating another quote's strike and expiry"
NO_SOLUTION = "with no volatility that explains the price"
NOT_CONVERGED = "where the solver did not converge"
SPARSE_EXPIRY = f"on expiries with under {MIN_STRIKES_PER_EXPIRY} usable strikes"


class BuildSurfaceInteractor(BuildSurfaceInputBoundary):
    def __init__(
        self,
        presenter: BuildSurfaceOutputBoundary,
        loader: FilteredChainLoader,
        solve_implied_vol: SolveImpliedVolInputBoundary,
        interpolator: SurfaceInterpolator,
        clock: Callable[[], datetime],
    ) -> None:
        self._presenter = presenter
        self._loader = loader
        self._solve_implied_vol = solve_implied_vol
        self._interpolator = interpolator
        self._clock = clock

    def execute(self, input_data: BuildSurfaceInputData) -> None:
        try:
            chain = self._loader.load(input_data.ticker)
        except ChainLoadError as error:
            self._presenter.present_load_failure(error.ticker, error.problem)
            return

        left_out = Counter(chain.removed)
        candidates = _select(chain.quotes, chain.market, left_out)
        result = self._solve_implied_vol.execute(SolveImpliedVolInputData(chain.market, candidates))
        left_out[NO_SOLUTION] += result.without_solution
        left_out[NOT_CONVERGED] += result.not_converged

        by_expiry: defaultdict[date, list[SolvedQuote]] = defaultdict(list)
        for solved in result.solved:
            by_expiry[solved.quote.expiry].append(solved)
        slices: dict[date, list[SolvedQuote]] = {}
        for expiry in sorted(by_expiry):
            smile = by_expiry[expiry]
            if len(smile) >= MIN_STRIKES_PER_EXPIRY:
                slices[expiry] = sorted(smile, key=lambda solved: solved.quote.contract.strike)
            else:
                left_out[SPARSE_EXPIRY] += len(smile)

        usage = QuoteUsage(
            used=sum(len(smile) for smile in slices.values()),
            left_out={reason: count for reason, count in left_out.items() if count},
        )
        if len(slices) < MIN_EXPIRIES:
            self._presenter.present_too_little_data(chain.ticker, usage)
            return

        surface = self._interpolator.interpolate(
            [
                VolatilityPoint(
                    log_moneyness=_log_moneyness(solved.quote.contract, chain.market),
                    time_to_expiry=solved.quote.contract.time_to_expiry,
                    volatility=solved.volatility,
                )
                for smile in slices.values()
                for solved in smile
            ]
        )
        self._presenter.present_success(
            BuildSurfaceOutputData(
                ticker=chain.ticker,
                spot=chain.market.spot,
                rate=chain.market.rate,
                dividend_yield=chain.market.dividend_yield,
                age=self._clock() - chain.fetched_at,
                is_offline_copy=chain.is_offline_copy,
                usage=usage,
                surface=_surface_output(surface),
                smiles=tuple(
                    SmileOutputData(
                        expiry=expiry,
                        strikes=tuple(solved.quote.contract.strike for solved in smile),
                        volatilities=tuple(solved.volatility for solved in smile),
                    )
                    for expiry, smile in slices.items()
                ),
            )
        )


def _log_moneyness(contract: OptionContract, market: MarketInputs) -> float:
    """ln(K / F), with forward price F = S * e^((r - q)T)."""
    growth = (market.rate - market.dividend_yield) * contract.time_to_expiry
    return math.log(contract.strike / market.spot) - growth


def _select(
    quotes: tuple[OptionQuote, ...], market: MarketInputs, left_out: Counter[str]
) -> list[OptionQuote]:
    """Out-of-the-money quotes, at most one per strike and expiry.

    Out-of-the-money options carry the smaller early exercise premium, and each
    strike has just one: the put below the forward price, the call from it upward.
    """
    selected: dict[tuple[date, float], OptionQuote] = {}
    for quote in quotes:
        contract = quote.contract
        wanted = OptionType.CALL if _log_moneyness(contract, market) >= 0 else OptionType.PUT
        key = (quote.expiry, contract.strike)
        if contract.time_to_expiry < MIN_YEARS_TO_EXPIRY:
            left_out[EXPIRING] += 1
        elif contract.option_type is not wanted:
            left_out[IN_THE_MONEY] += 1
        elif key in selected:
            left_out[DUPLICATE] += 1
        else:
            selected[key] = quote
    return list(selected.values())


def _surface_output(surface: VolatilitySurface) -> SurfaceOutputData:
    return SurfaceOutputData(
        log_moneyness=tuple(surface.log_moneyness.tolist()),
        times_to_expiry=tuple(surface.times_to_expiry.tolist()),
        volatilities=tuple(
            tuple(None if math.isnan(value) else value for value in row)
            for row in surface.volatilities.tolist()
        ),
    )
