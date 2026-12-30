import numpy as np
import pytest

from vol_surface.domain.surface import VolatilitySurface


def test_rejects_a_grid_that_does_not_match_its_axes() -> None:
    with pytest.raises(ValueError, match="grid"):
        VolatilitySurface(np.array([0.0, 1.0]), np.array([1.0, 2.0, 3.0]), np.ones((2, 3)))


def test_rejects_axes_that_do_not_increase() -> None:
    with pytest.raises(ValueError, match="times_to_expiry"):
        VolatilitySurface(np.array([0.0, 1.0]), np.array([2.0, 1.0]), np.ones((2, 2)))


def test_term_structure_follows_the_nearest_column_and_skips_gaps() -> None:
    volatilities = np.array([[0.3, 0.2], [np.nan, 0.25], [0.4, np.nan]])
    surface = VolatilitySurface(np.array([-0.1, 0.1]), np.array([0.5, 1.0, 2.0]), volatilities)
    assert surface.term_structure(-0.09) == [(0.5, 0.3), (2.0, 0.4)]
    assert surface.term_structure(5) == [(0.5, 0.2), (1.0, 0.25)]
