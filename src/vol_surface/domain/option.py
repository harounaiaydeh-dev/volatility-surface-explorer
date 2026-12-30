"""Option contracts and their market quotes."""

from dataclasses import dataclass
from datetime import date
from enum import Enum

from vol_surface.domain.validation import require_finite, require_positive


class OptionType(Enum):
    CALL = "call"
    PUT = "put"


@dataclass(frozen=True, slots=True)
class OptionContract:
    """`time_to_expiry` is in years. Whether it can be exercised early is up to the model."""

    strike: float
    time_to_expiry: float
    option_type: OptionType

    def __post_init__(self) -> None:
        require_positive("strike", self.strike)
        require_positive("time to expiry", self.time_to_expiry)


@dataclass(frozen=True, slots=True)
class OptionQuote:
    """What the market shows for a contract. A bid or ask of zero means nobody is quoting one."""

    contract: OptionContract
    expiry: date
    bid: float
    ask: float
    volume: int
    open_interest: int

    def __post_init__(self) -> None:
        require_finite("bid", self.bid)
        require_finite("ask", self.ask)

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2
