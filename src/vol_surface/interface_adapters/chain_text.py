"""Wording shared by the screens that load an options chain."""

from collections.abc import Mapping
from datetime import timedelta

from vol_surface.use_cases.filtered_chain import LoadProblem

LOAD_MESSAGES = {
    LoadProblem.NO_TICKER: "Enter a ticker, such as AAPL.",
    LoadProblem.UNKNOWN_TICKER: "No ticker called {ticker} was found.",
    LoadProblem.NO_OPTIONS: "{ticker} has no listed options.",
    LoadProblem.UNAVAILABLE: (
        "Could not reach the market data source, and there is no saved data for {ticker}. "
        "Check your connection and try again."
    ),
}
MARKET_CLOSED_HINT = "Bids and asks are often missing while the market is closed."


def _age(age: timedelta) -> str:
    """The age in its largest whole unit, or "" if under a minute."""
    minutes = int(age.total_seconds() // 60)
    for size, unit in ((24 * 60, "day"), (60, "hour"), (1, "minute")):
        if minutes >= size:
            count = minutes // size
            return f"{count} {unit}{'' if count == 1 else 's'} ago"
    return ""


def describe_age(age: timedelta, is_offline_copy: bool) -> str:
    """What the user should know about the data's age, or "" if it is fresh."""
    text = _age(age)
    if is_offline_copy:
        return (
            "Could not reach the market data source. "
            f"Showing data saved {text or 'less than a minute ago'}."
        )
    return f"Showing data saved {text}." if text else ""


def describe_market(ticker: str, spot: float, rate: float, dividend_yield: float) -> str:
    return (
        f"{ticker} at {spot:,.2f}. Assumes a {rate:.2%} interest rate "
        f"and a {dividend_yield:.2%} dividend yield."
    )


def count_by_reason(counts: Mapping[str, int]) -> str:
    return "; ".join(f"{count:,} {reason}" for reason, count in counts.items())
