"""What the price option use case produces."""

from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True, slots=True)
class PriceOptionOutputData:
    """Greeks are raw derivatives: vega and rho per 1.00 change, theta per year."""

    price: float
    standard_error: float | None  # None when the model is exact
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


class InputProblem(Enum):
    NOT_A_NUMBER = "not a number"
    NOT_POSITIVE = "not positive"
