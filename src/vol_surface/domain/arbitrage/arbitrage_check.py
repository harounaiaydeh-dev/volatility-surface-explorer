"""Interface for arbitrage checks on option quotes, and what they report."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from vol_surface.domain.option import OptionQuote, OptionType

# Far below one cent, so it hides rounding error but no real profit.
MIN_PROFIT = 1e-6


@dataclass(frozen=True, slots=True)
class ArbitrageViolation:
    """Quotes for one expiry that would allow a trade with no risk and a certain profit."""

    expiry: date
    option_type: OptionType
    buy_strikes: tuple[float, ...]
    sell_strike: float
    profit: float  # per share sold, after paying the ask and receiving the bid


class ArbitrageCheck(ABC):
    @property
    @abstractmethod
    def problem(self) -> str:
        """What is wrong with the quotes it finds, in words a user would understand."""

    @abstractmethod
    def find(self, quotes: Sequence[OptionQuote]) -> list[ArbitrageViolation]:
        """Find every violation, in order of expiry. The quotes may be in any order."""
