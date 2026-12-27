"""What the pricing screen shows."""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class GreekState:
    name: str
    value: str
    meaning: str  # the change that moves the price by `value`, such as "per day"


@dataclass(frozen=True, slots=True)
class PriceOptionState:
    """Text ready for display. Empty values mean there is nothing to show."""

    price: str = ""
    standard_error: str = ""
    greeks: tuple[GreekState, ...] = ()  # in display order
    greeks_note: str = ""
    error: str = ""
    field_errors: Mapping[str, str] = field(default_factory=dict)
