"""What the volatility surface screen shows."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SurfaceState:
    """`volatilities[i][j]` belongs to `years[i]` and `log_moneyness[j]`; None is a gap."""

    log_moneyness: tuple[float, ...]
    years: tuple[float, ...]
    volatilities: tuple[tuple[float | None, ...], ...]  # percentages


@dataclass(frozen=True, slots=True)
class SmileState:
    label: str
    strikes: tuple[float, ...]
    volatilities: tuple[float, ...]  # percentages


@dataclass(frozen=True, slots=True)
class BuildSurfaceState:
    """Empty values mean there is nothing to show."""

    summary: str = ""
    notice: str = ""  # something the user should know about the data's age
    usage: str = ""
    error: str = ""
    spot: float = 0.0
    surface: SurfaceState | None = None
    smiles: tuple[SmileState, ...] = ()
