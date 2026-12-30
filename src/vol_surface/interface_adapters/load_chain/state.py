"""What the options chain screen shows."""

from dataclasses import dataclass

from vol_surface.interface_adapters.chain_text import Fact


@dataclass(frozen=True, slots=True)
class QuoteState:
    volume: int
    open_interest: int
    summary: str


@dataclass(frozen=True, slots=True)
class StrikeState:
    """The call and the put with this strike. None if there is no reliable quote."""

    strike: float
    call: QuoteState | None = None
    put: QuoteState | None = None


@dataclass(frozen=True, slots=True)
class ExpiryState:
    label: str
    strikes: tuple[StrikeState, ...]  # in rising order


@dataclass(frozen=True, slots=True)
class LoadChainState:
    """Empty values mean there is nothing to show."""

    facts: tuple[Fact, ...] = ()
    notice: str = ""  # something the user should know about the data's age
    detail: str = ""  # what was left out, and why
    rows: tuple[tuple[str, ...], ...] = ()  # one text per entry in COLUMNS
    error: str = ""
    spot: float = 0.0
    expiries: tuple[ExpiryState, ...] = ()  # the same quotes as `rows`, for the chart


COLUMNS = ("Expiry", "Strike", "Type", "Bid", "Ask", "Volume", "Open interest")
