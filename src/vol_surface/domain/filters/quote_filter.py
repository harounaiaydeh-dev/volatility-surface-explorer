"""Interface for filters that reject unreliable quotes."""

from abc import ABC, abstractmethod

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote


class QuoteFilter(ABC):
    @property
    @abstractmethod
    def reason(self) -> str:
        """Why this filter rejects quotes, in words a user would understand."""

    @abstractmethod
    def accepts(self, quote: OptionQuote, market: MarketInputs) -> bool: ...
