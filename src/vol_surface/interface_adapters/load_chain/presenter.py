"""Formats loaded options chains for the chain screen."""

from datetime import timedelta

from vol_surface.interface_adapters.load_chain.state import LoadChainState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.load_chain.output_boundary import LoadChainOutputBoundary
from vol_surface.use_cases.load_chain.output_data import (
    LoadChainOutputData,
    LoadChainProblem,
    QuoteOutputData,
)

MESSAGES = {
    LoadChainProblem.NO_TICKER: "Enter a ticker, such as AAPL.",
    LoadChainProblem.UNKNOWN_TICKER: "No ticker called {ticker} was found.",
    LoadChainProblem.NO_OPTIONS: "{ticker} has no listed options.",
    LoadChainProblem.UNAVAILABLE: (
        "Could not reach the market data source, and there is no saved data for {ticker}. "
        "Check your connection and try again."
    ),
}


def _age(age: timedelta) -> str:
    """The age in its largest whole unit, or "" if under a minute."""
    minutes = int(age.total_seconds() // 60)
    for size, unit in ((24 * 60, "day"), (60, "hour"), (1, "minute")):
        if minutes >= size:
            count = minutes // size
            return f"{count} {unit}{'' if count == 1 else 's'} ago"
    return ""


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
                summary=(
                    f"{output_data.ticker} at {output_data.spot:,.2f}. "
                    f"Assumes a {output_data.rate:.2%} interest rate "
                    f"and a {output_data.dividend_yield:.2%} dividend yield."
                ),
                notice=self._notice(output_data),
                removed=self._removed(output_data),
                rows=tuple(_row(quote) for quote in output_data.quotes),
            )
        )

    def present_failure(self, ticker: str, problem: LoadChainProblem) -> None:
        self._view_model.update(LoadChainState(error=MESSAGES[problem].format(ticker=ticker)))

    @staticmethod
    def _notice(output_data: LoadChainOutputData) -> str:
        age = _age(output_data.age)
        if output_data.is_offline_copy:
            return (
                "Could not reach the market data source. "
                f"Showing data saved {age or 'less than a minute ago'}."
            )
        return f"Showing data saved {age}." if age else ""

    @staticmethod
    def _removed(output_data: LoadChainOutputData) -> str:
        removed = sum(output_data.removed.values())
        kept = len(output_data.quotes)
        text = f"Kept {kept:,} of {kept + removed:,} quotes."
        if removed:
            reasons = "; ".join(
                f"{count:,} {reason}" for reason, count in output_data.removed.items()
            )
            text += f" Removed: {reasons}."
        if not kept:
            text += " Bids and asks are often missing while the market is closed."
        return text
