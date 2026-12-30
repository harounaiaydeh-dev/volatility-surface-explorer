"""What the build surface use case produces."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True, slots=True)
class OutlookOutputData:
    """What the options closest to the forward price expect by one expiry."""

    volatility: float
    low: float  # the price ends up between these two about 68% of the time
    high: float


@dataclass(frozen=True, slots=True)
class SmileOutputData:
    """The solved volatilities for one expiry, in order of strike."""

    expiry: date
    time_to_expiry: float
    forward: float
    strikes: tuple[float, ...]
    volatilities: tuple[float, ...]
    outlook: OutlookOutputData | None  # None if no strikes surround the forward price


@dataclass(frozen=True, slots=True)
class SurfaceOutputData:
    """`volatilities[i][j]` belongs to `times_to_expiry[i]` and `log_moneyness[j]`.

    It is None where no data supports a value.
    """

    log_moneyness: tuple[float, ...]
    times_to_expiry: tuple[float, ...]
    volatilities: tuple[tuple[float | None, ...], ...]
    forwards: tuple[float, ...]  # forward price at each time to expiry


@dataclass(frozen=True, slots=True)
class QuoteUsage:
    """How many quotes the surface uses, and why the others were left out."""

    used: int
    left_out: Mapping[str, int]  # reason -> number of quotes, only for reasons that applied


@dataclass(frozen=True, slots=True)
class BuildSurfaceOutputData:
    ticker: str
    spot: float
    rate: float
    dividend_yield: float
    age: timedelta
    is_offline_copy: bool
    usage: QuoteUsage
    surface: SurfaceOutputData
    smiles: tuple[SmileOutputData, ...]  # in order of expiry
