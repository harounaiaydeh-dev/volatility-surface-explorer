"""Formats loaded options chains for the chain screen."""

from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    count_by_reason,
    describe_age,
    describe_market,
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
        self._view_model.update(
            LoadChainState(
                summary=describe_market(
                    output_data.ticker,
                    output_data.spot,
                    output_data.rate,
                    output_data.dividend_yield,
                ),
                notice=describe_age(output_data.age, output_data.is_offline_copy),
                removed=self._removed(output_data),
                rows=tuple(_row(quote) for quote in output_data.quotes),
            )
        )

    def present_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(LoadChainState(error=LOAD_MESSAGES[problem].format(ticker=ticker)))

    @staticmethod
    def _removed(output_data: LoadChainOutputData) -> str:
        removed = sum(output_data.removed.values())
        kept = len(output_data.quotes)
        text = f"Kept {kept:,} of {kept + removed:,} quotes."
        if removed:
            text += f" Removed: {count_by_reason(output_data.removed)}."
        if not kept:
            text += " Bids and asks are often missing while the market is closed."
        return text
