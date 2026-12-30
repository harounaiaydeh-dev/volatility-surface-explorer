"""Formats loaded options chains for the chain screen."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date

from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    MARKET_CLOSED_HINT,
    describe_age,
    describe_left_out,
    format_date,
    market_facts,
    usage_fact,
)
from vol_surface.interface_adapters.load_chain.state import (
    ExpiryState,
    LoadChainState,
    QuoteState,
    StrikeState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.filtered_chain import LoadProblem
from vol_surface.use_cases.load_chain.output_boundary import LoadChainOutputBoundary
from vol_surface.use_cases.load_chain.output_data import (
    LoadChainOutputData,
    QuoteOutputData,
)


def _row(quote: QuoteOutputData) -> tuple[str, ...]:
    return (
        quote.expiry.isoformat(),
        f"{quote.strike:,.2f}",
        quote.option_type.capitalize(),
        f"{quote.bid:,.2f}",
        f"{quote.ask:,.2f}",
        f"{quote.volume:,}",
        f"{quote.open_interest:,}",
    )


def _quote_state(quote: QuoteOutputData | None) -> QuoteState | None:
    if quote is None:
        return None
    return QuoteState(
        volume=quote.volume,
        open_interest=quote.open_interest,
        summary=(
            f"{quote.option_type.capitalize()}: {quote.bid:,.2f} bid, {quote.ask:,.2f} ask, "
            f"{quote.volume:,} traded, {quote.open_interest:,} open"
        ),
    )


def _by_expiry(quotes: Iterable[QuoteOutputData]) -> tuple[ExpiryState, ...]:
    grouped: defaultdict[date, defaultdict[float, dict[str, QuoteOutputData]]]
    grouped = defaultdict(lambda: defaultdict(dict))
    for quote in quotes:
        grouped[quote.expiry][quote.strike][quote.option_type] = quote
    return tuple(
        ExpiryState(
            label=format_date(expiry),
            strikes=tuple(
                StrikeState(strike, _quote_state(pair.get("call")), _quote_state(pair.get("put")))
                for strike, pair in sorted(strikes.items())
            ),
        )
        for expiry, strikes in sorted(grouped.items())
    )


class LoadChainPresenter(LoadChainOutputBoundary):
    def __init__(self, view_model: ViewModel[LoadChainState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: LoadChainOutputData) -> None:
        hint = "" if output_data.quotes else MARKET_CLOSED_HINT
        self._view_model.update(
            LoadChainState(
                facts=(
                    *market_facts(
                        output_data.ticker,
                        output_data.spot,
                        output_data.rate,
                        output_data.dividend_yield,
                    ),
                    usage_fact("Quotes kept", len(output_data.quotes), output_data.removed),
                ),
                notice=describe_age(output_data.age, output_data.is_offline_copy),
                detail=" ".join(filter(None, (describe_left_out(output_data.removed), hint))),
                rows=tuple(_row(quote) for quote in output_data.quotes),
                spot=output_data.spot,
                expiries=_by_expiry(output_data.quotes),
            )
        )

    def present_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(LoadChainState(error=LOAD_MESSAGES[problem].format(ticker=ticker)))
