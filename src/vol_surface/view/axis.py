"""Round numbers to write along the bottom of a chart."""

import math

_BETWEEN = 72  # pixels between two numbers, at least


def round_step(least: float) -> float:
    """The smallest of 1, 2, 5, 10, 20, 50 and so on that is not below `least`."""
    power = 10.0 ** math.floor(math.log10(least))
    return next(factor * power for factor in (1, 2, 5, 10) if factor * power >= least)


def round_numbers(low: float, high: float, width: float) -> list[tuple[float, str]]:
    """Values from `low` to `high` with their texts, as many as fit in `width` pixels."""
    step = round_step(_BETWEEN * (high - low) / max(width, 1))
    decimals = 0 if step >= 1 else 2
    values = [index * step for index in range(math.ceil(low / step), int(high / step) + 1)]
    return [(value, f"{value:,.{decimals}f}") for value in values]
