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
class SmileState:
    label: str
    years: float
    log_moneyness: tuple[float, ...]  # places the strikes on the surface
    strikes: tuple[float, ...]
    volatilities: tuple[float, ...]  # percentages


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
