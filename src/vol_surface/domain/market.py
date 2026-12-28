"""Market conditions an option is priced under."""

import math
from dataclasses import dataclass

from vol_surface.domain.validation import require_finite, require_positive


@dataclass(frozen=True, slots=True)
class MarketInputs:
    """Rates are annual, continuously compounded decimals (0.05 is 5%) and may be negative."""

    spot: float
    rate: float
    dividend_yield: float = 0.0

    def __post_init__(self) -> None:
        require_positive("spot", self.spot)
        require_finite("rate", self.rate)
        require_finite("dividend yield", self.dividend_yield)

    def forward(self, years: float) -> float:
        """The price to agree on today for buying the asset in `years`: S * e^((r - q)T)."""
        return self.spot * math.exp((self.rate - self.dividend_yield) * years)
