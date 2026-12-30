"""What the arbitrage screen shows."""

from dataclasses import dataclass

from vol_surface.interface_adapters.chain_text import Fact


@dataclass(frozen=True, slots=True)
class PointState:
    x: float
    y: float
    reading: tuple[str, str]  # what to say when the mouse is over it


@dataclass(frozen=True, slots=True)
class MarkState:
    """A point that is part of the problem."""

    x: float
    y: float
    text: str


@dataclass(frozen=True, slots=True)
class FindingChart:
    """Values along a line, one of which cannot be right."""

    axis: str
    points: tuple[PointState, ...]  # from left to right, without the wrong one
    compared: tuple[MarkState, ...]  # what the wrong one contradicts
    wrong: MarkState
    wrong_by: str
    limit: float  # where the wrong one would stop being a problem


@dataclass(frozen=True, slots=True)
class FindingState:
    amount: str  # how large the problem is
    unit: str
    title: str
    place: str  # which options it is about
    explanation: str
    note: str  # the part of the explanation that the chart leaves out
    chart: FindingChart


@dataclass(frozen=True, slots=True)
class CheckArbitrageState:
    """Empty values mean there is nothing to show."""

    facts: tuple[Fact, ...] = ()
    notice: str = ""  # something the user should know about the data's age
    title: str = ""  # the result in a few words
    detail: str = ""  # what the title does not say
    rows: tuple[tuple[str, ...], ...] = ()  # one text per entry in COLUMNS
    error: str = ""
    findings: tuple[FindingState, ...] = ()  # the same as `rows`, for the charts


COLUMNS = ("Expiry", "Problem", "Details", "Profit per share")
