"""Option contracts."""

from dataclasses import dataclass
from enum import Enum

from vol_surface.domain.validation import require_positive


class OptionType(Enum):
    CALL = "call"
    PUT = "put"


@dataclass(frozen=True, slots=True)
class OptionContract:
    """A European option. `time_to_expiry` is in years."""

    strike: float
    time_to_expiry: float
    option_type: OptionType

    def __post_init__(self) -> None:
        require_positive("strike", self.strike)
        require_positive("time to expiry", self.time_to_expiry)
