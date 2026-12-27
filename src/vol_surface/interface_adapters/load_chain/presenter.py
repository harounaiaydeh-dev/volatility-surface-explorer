"""Formats loaded options chains for the chain screen."""

from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    MARKET_CLOSED_HINT,
    describe_age,
    describe_left_out,
    market_facts,
    usage_fact,
)
from vol_surface.interface_adapters.load_chain.state import LoadChainState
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
            )
        )

    def present_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(LoadChainState(error=LOAD_MESSAGES[problem].format(ticker=ticker)))
