"""What the arbitrage screen shows."""

from dataclasses import dataclass

from vol_surface.interface_adapters.chain_text import Fact

Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class PriceChart:
    """Prices of one expiry's calls or puts, one of which is too high."""

    strikes: tuple[float, ...]  # in rising order
    bids: tuple[float, ...]
    asks: tuple[float, ...]
    buys: tuple[Point, ...]  # strike and ask
    sell: Point  # strike and bid
    limit: float  # the most that the option to sell could fairly fetch


@dataclass(frozen=True, slots=True)
class MoveChart:
    """How far the price is expected to move by each expiry, which should never fall."""

    years: tuple[float, ...]
    moves: tuple[float, ...]  # percentages
    near: Point
    far: Point


@dataclass(frozen=True, slots=True)
class FindingState:
    title: str
    summary: str  # where it is, and what it is worth
    explanation: str
    chart: PriceChart | MoveChart


@dataclass(frozen=True, slots=True)
class CheckArbitrageState:
    """Empty values mean there is nothing to show."""

    facts: tuple[Fact, ...] = ()
    notice: str = ""  # something the user should know about the data's age
    detail: str = ""  # what the figures and rows do not say
    rows: tuple[tuple[str, ...], ...] = ()  # one text per entry in COLUMNS
    error: str = ""
    findings: tuple[FindingState, ...] = ()  # the same as `rows`, for the charts


COLUMNS = ("Expiry", "Problem", "Details", "Profit per share")
