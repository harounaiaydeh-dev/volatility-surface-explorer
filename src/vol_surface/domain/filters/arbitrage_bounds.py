"""Rejects prices no volatility could explain."""

from vol_surface.domain.filters.quote_filter import QuoteFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote
from vol_surface.domain.pricing.bounds import BoundsRule, price_bounds

# A price in whole cents and a bound worked out from the spot can differ by rounding error.
_ROUNDING = 1e-9


class ArbitrageBoundsFilter(QuoteFilter):
    """Accepts a price right on the lower bound, which is common deep in the money: it
    only means that the option is worth what exercising it pays."""

    def __init__(self, bounds: BoundsRule = price_bounds) -> None:
        self._bounds = bounds

    @property
    def reason(self) -> str:
        return "outside the no-arbitrage bounds"

    def accepts(self, quote: OptionQuote, market: MarketInputs) -> bool:
        lower, upper = self._bounds(quote.contract, market)
        return quote.mid > 0 and lower - _ROUNDING <= quote.mid < upper
