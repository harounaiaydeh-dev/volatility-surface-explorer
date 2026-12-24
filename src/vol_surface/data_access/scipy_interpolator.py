"""Fits volatility surfaces with SciPy."""

from collections import defaultdict
from collections.abc import Sequence

import numpy as np
from scipy.interpolate import PchipInterpolator

from vol_surface.domain.surface import VolatilityPoint, VolatilitySurface
from vol_surface.use_cases.gateways import SurfaceInterpolator


class ScipyInterpolator(SurfaceInterpolator):
    """Interpolates along each expiry's smile, then between expiries.

    Along a smile it uses PCHIP, a cubic that never overshoots the points it joins.
    Between expiries, total variance (volatility squared times time) is linear at
    fixed log-moneyness.
    """

    def __init__(self, moneyness_steps: int = 81, time_steps: int = 61) -> None:
        self._moneyness_steps = moneyness_steps
        self._time_steps = time_steps

    def interpolate(self, points: Sequence[VolatilityPoint]) -> VolatilitySurface:
        smiles: defaultdict[float, dict[float, float]] = defaultdict(dict)
        for point in points:
            smiles[point.time_to_expiry][point.log_moneyness] = point.volatility
        if len(smiles) < 2 or min(len(smile) for smile in smiles.values()) < 2:
            raise ValueError("need at least two expiries, each with at least two strikes")

        moneyness = [point.log_moneyness for point in points]
        grid = np.linspace(min(moneyness), max(moneyness), self._moneyness_steps)
        expiries = np.array(sorted(smiles))
        # Total variance per expiry, NaN beyond that expiry's own strikes.
        variances = np.empty((len(expiries), len(grid)))
        for row, expiry in enumerate(expiries):
            strikes, volatilities = zip(*sorted(smiles[expiry].items()), strict=True)
            fitted = PchipInterpolator(strikes, volatilities, extrapolate=False)(grid)
            variances[row] = fitted**2 * expiry

        # Even steps in the square root of time put more rows where expiries crowd together.
        times = np.linspace(np.sqrt(expiries[0]), np.sqrt(expiries[-1]), self._time_steps) ** 2
        times[0], times[-1] = expiries[0], expiries[-1]  # undo rounding from the square root
        after = np.clip(np.searchsorted(expiries, times), 1, len(expiries) - 1)
        before = after - 1
        weight = ((times - expiries[before]) / (expiries[after] - expiries[before]))[:, None]
        variance = (1 - weight) * variances[before] + weight * variances[after]
        # Exactly on an expiry the other one has no say, even where it is NaN.
        variance = np.where(weight == 0, variances[before], variance)
        variance = np.where(weight == 1, variances[after], variance)
        return VolatilitySurface(grid, times, np.sqrt(variance / times[:, None]))
