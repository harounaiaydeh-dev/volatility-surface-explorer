"""Option price sensitivities."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Greeks:
    """Raw derivatives of the price, not scaled to market quoting conventions.

    Traders usually quote vega and rho per percentage point (divide by 100) and
    theta per day (divide by 365). That scaling is left to the presentation layer.
    """

    delta: float  # per 1.00 change in spot
    gamma: float  # change in delta per 1.00 change in spot
    vega: float  # per 1.00 change in volatility (100 percentage points)
    theta: float  # per year of time passing
    rho: float  # per 1.00 change in the interest rate
