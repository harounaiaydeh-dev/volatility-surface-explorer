"""Rejects quotes whose bid and ask disagree too much to trust the middle."""

from vol_surface.domain.filters.quote_filter import QuoteFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote


class SpreadFilter(QuoteFilter):
    """`max_relative_spread` is a fraction of the mid price. Crossed quotes are rejected too."""

    def __init__(self, max_relative_spread: float = 0.5) -> None:
        self._max_relative_spread = max_relative_spread

    @property
    def reason(self) -> str:
        return "bid and ask too far apart, or crossed"

    def accepts(self, quote: OptionQuote, market: MarketInputs) -> bool:
        return 0 <= quote.ask - quote.bid <= self._max_relative_spread * quote.mid
