"""Options chains."""

from dataclasses import dataclass
from datetime import datetime

from vol_surface.domain.option import OptionQuote


@dataclass(frozen=True, slots=True)
class OptionsChain:
    """Every quote for one ticker at one moment.

    The quotes' times to expiry are measured from `fetched_at`, so a saved chain
    still prices correctly later.
    """

    ticker: str
    spot: float
    dividend_yield: float
    fetched_at: datetime  # timezone-aware
    quotes: tuple[OptionQuote, ...]
