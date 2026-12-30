"""Builds a volatility surface from a ticker's options chain."""

import math
from collections.abc import Callable, Sequence
from datetime import date, datetime

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.outlook import at_the_money_volatility, expected_range
from vol_surface.domain.surface import VolatilitySurface
from vol_surface.use_cases.build_surface.input_boundary import BuildSurfaceInputBoundary
from vol_surface.use_cases.build_surface.input_data import BuildSurfaceInputData
from vol_surface.use_cases.build_surface.output_boundary import BuildSurfaceOutputBoundary
from vol_surface.use_cases.build_surface.output_data import (
    BuildSurfaceOutputData,
    OutlookOutputData,
    QuoteUsage,
    SmileOutputData,
    SurfaceOutputData,
)
from vol_surface.use_cases.filtered_chain import ChainLoadError, FilteredChainLoader
from vol_surface.use_cases.solve_implied_vol.output_data import SolvedQuote
from vol_surface.use_cases.surface_builder import SurfaceBuilder, volatility_point


class BuildSurfaceInteractor(BuildSurfaceInputBoundary):
    def __init__(
        self,
        presenter: BuildSurfaceOutputBoundary,
        loader: FilteredChainLoader,
        builder: SurfaceBuilder,
        clock: Callable[[], datetime],
    ) -> None:
        self._presenter = presenter
        self._loader = loader
        self._builder = builder
        self._clock = clock

    def execute(self, input_data: BuildSurfaceInputData) -> None:
        try:
            chain = self._loader.load(input_data.ticker)
        except ChainLoadError as error:
            self._presenter.present_load_failure(error.ticker, error.problem)
            return

        built = self._builder.build(chain)
        usage = QuoteUsage(
            used=sum(len(smile) for smile in built.smiles.values()), left_out=built.left_out
        )
        if built.surface is None:
            self._presenter.present_too_little_data(chain.ticker, usage)
            return

        self._presenter.present_success(
            BuildSurfaceOutputData(
                ticker=chain.ticker,
                spot=chain.market.spot,
                rate=chain.market.rate,
                dividend_yield=chain.market.dividend_yield,
                age=self._clock() - chain.fetched_at,
                is_offline_copy=chain.is_offline_copy,
                usage=usage,
                surface=_surface_output(built.surface, chain.market),
                smiles=tuple(
                    _smile_output(expiry, smile, chain.market)
                    for expiry, smile in built.smiles.items()
                ),
            )
        )


def _smile_output(
    expiry: date, smile: Sequence[SolvedQuote], market: MarketInputs
) -> SmileOutputData:
    years = smile[0].quote.contract.time_to_expiry
    forward = market.forward(years)
    volatility = at_the_money_volatility([volatility_point(solved, market) for solved in smile])
    outlook = None
    if volatility is not None:
        low, high = expected_range(forward, volatility, years)
        outlook = OutlookOutputData(volatility, low, high)
    return SmileOutputData(
        expiry=expiry,
        time_to_expiry=years,
        forward=forward,
        strikes=tuple(solved.quote.contract.strike for solved in smile),
        volatilities=tuple(solved.volatility for solved in smile),
        outlook=outlook,
    )


def _surface_output(surface: VolatilitySurface, market: MarketInputs) -> SurfaceOutputData:
    return SurfaceOutputData(
        log_moneyness=tuple(surface.log_moneyness.tolist()),
        times_to_expiry=tuple(surface.times_to_expiry.tolist()),
        volatilities=tuple(
            tuple(None if math.isnan(value) else value for value in row)
            for row in surface.volatilities.tolist()
        ),
        forwards=tuple(market.forward(years) for years in surface.times_to_expiry.tolist()),
    )
