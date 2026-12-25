"""Interface for arbitrage checks on option quotes, and what they report."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from vol_surface.domain.option import OptionQuote, OptionType


@dataclass(frozen=True, slots=True)
class ArbitrageViolation:
    """Quotes for one expiry that would allow a trade with no risk and a certain profit."""

    expiry: date
    option_type: OptionType
    buy_strike: float
    sell_strike: float
    profit: float  # per share, after paying the ask and receiving the bid


class ArbitrageCheck(ABC):
    @abstractmethod
    def find(self, quotes: Sequence[OptionQuote]) -> list[ArbitrageViolation]:
        """Find every violation, in order of expiry. The quotes may be in any order."""
