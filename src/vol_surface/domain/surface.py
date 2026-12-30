"""Implied volatility points and the surface fitted through them."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class VolatilityPoint:
    """One solved volatility. `log_moneyness` is ln(K / F), with F the forward price."""

    log_moneyness: float
    time_to_expiry: float  # in years
    volatility: float


@dataclass(frozen=True, slots=True, eq=False)
class VolatilitySurface:
    """Volatilities on a grid, with NaN where no data supports a value.

    `volatilities[i, j]` belongs to `times_to_expiry[i]` and `log_moneyness[j]`.
    """

    log_moneyness: NDArray[np.float64]
    times_to_expiry: NDArray[np.float64]
    volatilities: NDArray[np.float64]

    def __post_init__(self) -> None:
        expected = (len(self.times_to_expiry), len(self.log_moneyness))
        if self.volatilities.shape != expected:
            raise ValueError(f"expected a {expected} grid, got {self.volatilities.shape}")
        for name, axis in (
            ("log_moneyness", self.log_moneyness),
            ("times_to_expiry", self.times_to_expiry),
        ):
            if not np.all(np.diff(axis) > 0):
                raise ValueError(f"{name} must be increasing")

    def term_structure(self, log_moneyness: float) -> list[tuple[float, float]]:
        """Years and volatility along the grid column nearest to `log_moneyness`, without gaps."""
        column = int(np.argmin(np.abs(self.log_moneyness - log_moneyness)))
        return [
            (float(years), float(volatility))
            for years, volatility in zip(
                self.times_to_expiry, self.volatilities[:, column], strict=True
            )
            if not np.isnan(volatility)
        ]
