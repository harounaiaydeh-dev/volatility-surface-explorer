import pytest

from vol_surface.view.axis import round_numbers, round_step


@pytest.mark.parametrize(("least", "step"), [(0.3, 0.5), (1, 1), (1.2, 2), (4.1, 5), (70, 100)])
def test_steps_are_round(least: float, step: float) -> None:
    assert round_step(least) == pytest.approx(step)


def test_numbers_stay_between_the_ends_and_apart() -> None:
    assert round_numbers(52, 118, 400) == [(60, "60"), (80, "80"), (100, "100")]
    assert round_numbers(0.02, 1.1, 200) == [(0.5, "0.50"), (1.0, "1.00")]
