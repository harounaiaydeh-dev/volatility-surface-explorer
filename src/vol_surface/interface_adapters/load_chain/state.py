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
class BalanceState:
    """How many contracts there are of either type, and what stands out about it."""

    title: str
    calls: int
    puts: int


@dataclass(frozen=True, slots=True)
class ExpiryState:
    label: str
    years: float  # until then
    strikes: tuple[StrikeState, ...]  # in rising order
    rows: tuple[tuple[str, ...], ...]  # the same quotes, with one text per entry in COLUMNS
    volume: BalanceState
    open_interest: BalanceState


@dataclass(frozen=True, slots=True)
class LoadChainState:
    """Empty values mean there is nothing to show."""

    facts: tuple[Fact, ...] = ()
    notice: str = ""  # something the user should know about the data's age
    detail: str = ""  # what was left out, and why
    error: str = ""
    spot: float = 0.0
    expiries: tuple[ExpiryState, ...] = ()  # in rising order


COLUMNS = ("Type", "Strike", "Bid", "Ask", "Volume", "Open interest")
