"""What the pricing screen shows."""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class PriceOptionState:
    """Text ready for display. Empty values mean there is nothing to show."""

    price: str = ""
    standard_error: str = ""
    greeks: tuple[tuple[str, str], ...] = ()  # (label, value) in display order
    greeks_note: str = ""
    error: str = ""
    field_errors: Mapping[str, str] = field(default_factory=dict)
