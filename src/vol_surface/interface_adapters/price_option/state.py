"""What the pricing screen shows."""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class GreekState:
    name: str
    value: str
    meaning: str  # when the price changes by `value`, such as "for each day that passes"


@dataclass(frozen=True, slots=True)
class ValueState:
    """What the option is worth at each stock price, for the chart."""

    spots: tuple[float, ...]
    today: tuple[float, ...]
    at_expiry: tuple[float, ...]
    spot: float  # the current one, and what the option is worth there
    price: float


@dataclass(frozen=True, slots=True)
class PriceOptionState:
    """Text ready for display. Empty values mean there is nothing to show."""

    price: str = ""
    standard_error: str = ""
    greeks: tuple[GreekState, ...] = ()  # in display order
    values: ValueState | None = None
    error: str = ""
    field_errors: Mapping[str, str] = field(default_factory=dict)
