"""What the volatility surface screen shows."""

from dataclasses import dataclass

from vol_surface.interface_adapters.chain_text import Fact


@dataclass(frozen=True, slots=True)
class SurfaceState:
    """`volatilities[i][j]` belongs to `years[i]` and `log_moneyness[j]`; None is a gap."""

    log_moneyness: tuple[float, ...]
    years: tuple[float, ...]
    volatilities: tuple[tuple[float | None, ...], ...]  # percentages
    strikes: tuple[tuple[float, ...], ...]  # for labels, laid out like `volatilities`


@dataclass(frozen=True, slots=True)
class OutlookState:
    """What options close to the forward price expect by one expiry."""

    volatility: float  # a percentage
    low: float
    high: float


@dataclass(frozen=True, slots=True)
class SmileState:
    label: str
    title: str  # what stands out about its volatilities
    years: float
    log_moneyness: tuple[float, ...]  # places the strikes on the surface
    strikes: tuple[float, ...]
    volatilities: tuple[float, ...]  # percentages
    outlook: OutlookState | None  # None if no strikes surround the forward price
    volatility_text: str  # these two put the outlook into words, or say why there is none
    range_text: str


@dataclass(frozen=True, slots=True)
class BuildSurfaceState:
    """Empty values mean there is nothing to show."""

    facts: tuple[Fact, ...] = ()
    notice: str = ""  # something the user should know about the data's age
    detail: str = ""  # what was left out, and why
    error: str = ""
    spot: float = 0.0
    surface: SurfaceState | None = None
    smiles: tuple[SmileState, ...] = ()
    term_title: str = ""  # what stands out from one expiry to the next
