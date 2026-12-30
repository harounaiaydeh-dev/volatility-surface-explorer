"""Wording shared by the screens that load an options chain."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta

from vol_surface.use_cases.filtered_chain import LoadProblem


@dataclass(frozen=True, slots=True)
class Fact:
    """A figure to show with its name."""

    name: str
    value: str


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


def format_date(day: date) -> str:
    """Such as "30 Dec 2027". Tables keep 2027-12-30, because they sort by the text."""
    return f"{day.day} {day:%b %Y}"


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


def market_facts(ticker: str, spot: float, rate: float, dividend_yield: float) -> tuple[Fact, ...]:
    return (
        Fact("Ticker", ticker),
        Fact("Spot price", f"{spot:,.2f}"),
        Fact("Assumed rate", f"{rate:.2%}"),
        Fact("Dividend yield", f"{dividend_yield:.2%}"),
    )


def usage_fact(name: str, used: int, left_out: Mapping[str, int]) -> Fact:
    return Fact(name, f"{used:,} of {used + sum(left_out.values()):,}")


def describe_left_out(counts: Mapping[str, int]) -> str:
    if not counts:
        return ""
    return f"Left out: {', '.join(f'{count:,} {reason}' for reason, count in counts.items())}."
