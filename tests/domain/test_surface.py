import numpy as np
import pytest

from vol_surface.domain.surface import VolatilitySurface


def test_rejects_a_grid_that_does_not_match_its_axes() -> None:
    with pytest.raises(ValueError, match="grid"):
        VolatilitySurface(np.array([0.0, 1.0]), np.array([1.0, 2.0, 3.0]), np.ones((2, 3)))


def test_rejects_axes_that_do_not_increase() -> None:
    with pytest.raises(ValueError, match="times_to_expiry"):
        VolatilitySurface(np.array([0.0, 1.0]), np.array([2.0, 1.0]), np.ones((2, 2)))
