"""Rejects quotes nobody is really trading."""

from vol_surface.domain.filters.quote_filter import QuoteFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote


class LiquidityFilter(QuoteFilter):
    """Needs both a bid and an ask, and enough contracts traded today or still open."""

    def __init__(self, min_contracts: int = 10) -> None:
        self._min_contracts = min_contracts

    @property
    def reason(self) -> str:
        return "no bid or ask, or too little trading"

    def accepts(self, quote: OptionQuote, market: MarketInputs) -> bool:
        return (
            quote.bid > 0
            and quote.ask > 0
            and max(quote.volume, quote.open_interest) >= self._min_contracts
        )
