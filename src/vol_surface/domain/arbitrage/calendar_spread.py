"""Checks that total variance on the surface never falls as expiry gets longer."""

from dataclasses import dataclass

import numpy as np

from vol_surface.domain.surface import VolatilitySurface


@dataclass(frozen=True, slots=True)
class CalendarViolation:
    """A later expiry with less total variance than an earlier one at the same moneyness."""

    log_moneyness: float
    near_years: float
    far_years: float
    near_volatility: float
    far_volatility: float


class CalendarCheck:
    """Total variance, volatility squared times time, is how much movement is priced in.

    A longer period contains the shorter one, so it cannot hold less movement. If it
    does, the later option is too cheap compared with the earlier one. Volatility
    itself may fall with expiry, as long as it falls slowly enough.

    The surface is built from mid prices, so this points at prices that disagree,
    not at a trade that is sure to make money. Falls smaller than `tolerance`, a
    fraction of the earlier variance, are ignored for the same reason.
    """

    def __init__(self, tolerance: float = 0.01) -> None:
        if not 0 <= tolerance < 1:
            raise ValueError(f"tolerance must be at least 0 and below 1, got {tolerance}")
        self._tolerance = tolerance

    def find(self, surface: VolatilitySurface) -> list[CalendarViolation]:
        """Report each stretch of expiries that breaks the rule once, at its worst point."""
        years = surface.times_to_expiry
        variance = surface.volatilities**2 * years[:, None]
        # The most variance at any expiry so far. Skips gaps, where variance is NaN.
        highest = np.fmax.accumulate(variance, axis=0)
        shortfall = np.nan_to_num(1 - variance / highest, nan=0.0)

        violations: list[CalendarViolation] = []
        rows = np.flatnonzero(shortfall.max(axis=1) > self._tolerance)
        stretches = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1)
        for stretch in stretches:
            if len(stretch) == 0:  # np.split returns one empty part when nothing is wrong
                continue
            worst = np.argmax(shortfall[stretch])
            offset, column = np.unravel_index(worst, (len(stretch), variance.shape[1]))
            far = stretch[offset]
            near = np.nanargmax(variance[: far + 1, column])
            violations.append(
                CalendarViolation(
                    log_moneyness=float(surface.log_moneyness[column]),
                    near_years=float(years[near]),
                    far_years=float(years[far]),
                    near_volatility=float(surface.volatilities[near, column]),
                    far_volatility=float(surface.volatilities[far, column]),
                )
            )
        return violations
