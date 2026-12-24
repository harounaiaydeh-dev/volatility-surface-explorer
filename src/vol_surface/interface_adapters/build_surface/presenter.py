"""Formats volatility surfaces for the surface screen."""

from vol_surface.interface_adapters.build_surface.state import (
    BuildSurfaceState,
    SmileState,
    SurfaceState,
)
from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    count_by_reason,
    describe_age,
    describe_market,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.build_surface.output_boundary import BuildSurfaceOutputBoundary
from vol_surface.use_cases.build_surface.output_data import BuildSurfaceOutputData, QuoteUsage
from vol_surface.use_cases.filtered_chain import LoadProblem


def _usage(usage: QuoteUsage) -> str:
    total = usage.used + sum(usage.left_out.values())
    text = f"Used {usage.used:,} of {total:,} quotes."
    if usage.left_out:
        text += f" Left out: {count_by_reason(usage.left_out)}."
    return text


class BuildSurfacePresenter(BuildSurfaceOutputBoundary):
    def __init__(self, view_model: ViewModel[BuildSurfaceState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: BuildSurfaceOutputData) -> None:
        surface = output_data.surface
        self._view_model.update(
            BuildSurfaceState(
                summary=describe_market(
                    output_data.ticker,
                    output_data.spot,
                    output_data.rate,
                    output_data.dividend_yield,
                ),
                notice=describe_age(output_data.age, output_data.is_offline_copy),
                usage=_usage(output_data.usage),
                spot=output_data.spot,
                surface=SurfaceState(
                    log_moneyness=surface.log_moneyness,
                    years=surface.times_to_expiry,
                    volatilities=tuple(
                        tuple(None if value is None else value * 100 for value in row)
                        for row in surface.volatilities
                    ),
                ),
                smiles=tuple(
                    SmileState(
                        label=smile.expiry.isoformat(),
                        strikes=smile.strikes,
                        volatilities=tuple(value * 100 for value in smile.volatilities),
                    )
                    for smile in output_data.smiles
                ),
            )
        )

    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(
            BuildSurfaceState(error=LOAD_MESSAGES[problem].format(ticker=ticker))
        )

    def present_too_little_data(self, ticker: str, usage: QuoteUsage) -> None:
        self._view_model.update(
            BuildSurfaceState(
                error=(
                    f"{ticker} has too few reliable quotes or expiries to build a surface. "
                    "Bids and asks are often missing while the market is closed."
                ),
                usage=_usage(usage),
            )
        )
