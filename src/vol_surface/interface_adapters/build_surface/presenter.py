"""Formats volatility surfaces for the surface screen."""

import math

from vol_surface.interface_adapters.build_surface.state import (
    BuildSurfaceState,
    OutlookState,
    SmileState,
    SurfaceState,
)
from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    MARKET_CLOSED_HINT,
    Fact,
    describe_age,
    describe_left_out,
    format_date,
    market_facts,
    usage_fact,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.build_surface.output_boundary import BuildSurfaceOutputBoundary
from vol_surface.use_cases.build_surface.output_data import (
    BuildSurfaceOutputData,
    QuoteUsage,
    SmileOutputData,
)
from vol_surface.use_cases.filtered_chain import LoadProblem


def _quotes_used(usage: QuoteUsage) -> Fact:
    return usage_fact("Quotes used", usage.used, usage.left_out)


def _smile(smile: SmileOutputData) -> SmileState:
    label = format_date(smile.expiry)
    outlook = None
    volatility_text = range_text = (
        f"The strikes for {label} are all on one side of the forward price, "
        "so there is no reliable figure for it."
    )
    if smile.outlook is not None:
        found = smile.outlook
        outlook = OutlookState(found.volatility * 100, found.low, found.high)
        volatility_text = (
            f"Options expiring on {label} imply a volatility of {found.volatility:.1%} a year, "
            "for strikes at the forward price."
        )
        range_text = (
            f"By {label}, options put the price between {found.low:,.2f} and {found.high:,.2f} "
            "about two times in three. It is a measure of uncertainty, not a forecast."
        )
    return SmileState(
        label=label,
        years=smile.time_to_expiry,
        log_moneyness=tuple(math.log(strike / smile.forward) for strike in smile.strikes),
        strikes=smile.strikes,
        volatilities=tuple(value * 100 for value in smile.volatilities),
        outlook=outlook,
        volatility_text=volatility_text,
        range_text=range_text,
    )


class BuildSurfacePresenter(BuildSurfaceOutputBoundary):
    def __init__(self, view_model: ViewModel[BuildSurfaceState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: BuildSurfaceOutputData) -> None:
        surface = output_data.surface
        self._view_model.update(
            BuildSurfaceState(
                facts=(
                    *market_facts(
                        output_data.ticker,
                        output_data.spot,
                        output_data.rate,
                        output_data.dividend_yield,
                    ),
                    _quotes_used(output_data.usage),
                ),
                notice=describe_age(output_data.age, output_data.is_offline_copy),
                detail=describe_left_out(output_data.usage.left_out),
                spot=output_data.spot,
                surface=SurfaceState(
                    log_moneyness=surface.log_moneyness,
                    years=surface.times_to_expiry,
                    volatilities=tuple(
                        tuple(None if value is None else value * 100 for value in row)
                        for row in surface.volatilities
                    ),
                    strikes=tuple(
                        tuple(forward * math.exp(value) for value in surface.log_moneyness)
                        for forward in surface.forwards
                    ),
                ),
                smiles=tuple(_smile(smile) for smile in output_data.smiles),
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
                    f"{MARKET_CLOSED_HINT}"
                ),
                facts=(_quotes_used(usage),),
                detail=describe_left_out(usage.left_out),
            )
        )
