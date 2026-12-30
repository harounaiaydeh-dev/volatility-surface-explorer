"""What the price option use case produces."""

from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True, slots=True)
class ValuePoint:
    """What the option is worth if the stock is at `spot`."""

    spot: float
    today: float
    at_expiry: float


@dataclass(frozen=True, slots=True)
class PriceOptionOutputData:
    """Greeks are raw derivatives: vega and rho per 1.00 change, theta per year."""

    spot: float
    price: float
    standard_error: float | None  # None when the model is exact
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float
    values: tuple[ValuePoint, ...] = ()  # by spot price. Empty if one could not be worked out


class InputProblem(Enum):
    NOT_A_NUMBER = "not a number"
    NOT_POSITIVE = "not positive"
