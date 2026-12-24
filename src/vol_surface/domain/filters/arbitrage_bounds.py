"""Rejects prices no volatility could explain."""

from vol_surface.domain.filters.quote_filter import QuoteFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote
from vol_surface.domain.pricing.bounds import price_bounds


class ArbitrageBoundsFilter(QuoteFilter):
    @property
    def reason(self) -> str:
        return "price outside the no-arbitrage bounds"

    def accepts(self, quote: OptionQuote, market: MarketInputs) -> bool:
        lower, upper = price_bounds(quote.contract, market)
        return lower < quote.mid < upper
