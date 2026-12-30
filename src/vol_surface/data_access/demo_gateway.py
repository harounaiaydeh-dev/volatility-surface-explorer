"""Made-up options chains for use without a connection."""

import math
from collections.abc import Callable
from datetime import datetime, timedelta

from vol_surface.data_access.expiry import years_to_expiry
from vol_surface.domain.chain import OptionsChain
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.bounds import american_price_bounds
from vol_surface.use_cases.gateways import (
    LoadedChain,
    NoOptionsError,
    OptionsChainGateway,
    UnknownTickerError,
)

DEMO_TICKER = "DEMO"
NO_OPTIONS_TICKER = "NOOPT"  # shows what a ticker without options looks like

_SPOT = 100.0
_RATE = 0.04
_DIVIDEND_YIELD = 0.01
_MARKET = MarketInputs(_SPOT, _RATE, _DIVIDEND_YIELD)
_TREE_STEPS = 200  # exact enough for prices in whole cents
_EXPIRY_DAYS = (14, 30, 60, 91, 182, 365, 730)
_STRIKES = range(50, 155, 5)

# One call priced too high, for the arbitrage checks to find. It passes the filters
# because it is only wrong next to other quotes. It is in the money, so the surface,
# which uses out-of-the-money options, is not affected.
_OVERPRICED = (91, 85, OptionType.CALL)  # days to expiry, strike and type
_OVERPRICED_BY = 6.0


def demo_volatility(strike: float, years: float) -> float:
    """A typical equity shape: higher for low strikes, and flatter for later expiries."""
    x = math.log(strike / _SPOT) / math.sqrt(years + 0.25)
    return 0.22 - 0.10 * x + 0.12 * x * x


class DemoGateway(OptionsChainGateway):
    """American options, like those on real US stocks. Their prices follow `demo_volatility`,
    with some bad quotes mixed in for the filters and arbitrage checks to find."""

    def __init__(self, clock: Callable[[], datetime]) -> None:
        self._clock = clock
        self._model = BinomialTree(_TREE_STEPS)

    def load(self, ticker: str) -> LoadedChain:
        if ticker == NO_OPTIONS_TICKER:
            raise NoOptionsError(ticker)
        if ticker != DEMO_TICKER:
            raise UnknownTickerError(ticker)

        now = self._clock()
        quotes: list[OptionQuote] = []
        for days in _EXPIRY_DAYS:
            expiry = (now + timedelta(days=days)).date()
            years = years_to_expiry(expiry, now)
            for strike in _STRIKES:
                for option_type in OptionType:
                    contract = OptionContract(float(strike), years, option_type)
                    price = self._price(contract)
                    if (days, strike, option_type) == _OVERPRICED:
                        price += _OVERPRICED_BY
                    volume, open_interest = _activity(contract)
                    bid, ask = _bid_and_ask(price, contract, len(quotes))
                    quotes.append(OptionQuote(contract, expiry, bid, ask, volume, open_interest))
        return LoadedChain(OptionsChain(ticker, _SPOT, _DIVIDEND_YIELD, now, tuple(quotes)))

    def _price(self, contract: OptionContract) -> float:
        volatility = demo_volatility(contract.strike, contract.time_to_expiry)
        return self._model.price(contract, _MARKET, volatility).value


def _activity(contract: OptionContract) -> tuple[int, int]:
    """Contracts traded today, and contracts still open.

    Trading thins out away from the current price and for late expiries. Most of it is in
    out-of-the-money options, and strikes that are round numbers collect more open contracts.
    """
    is_call = contract.option_type is OptionType.CALL
    busiest = _SPOT + 5 if is_call else _SPOT - 5
    years = contract.time_to_expiry
    volume = 2000 * math.exp(-(((contract.strike - busiest) / 20) ** 2)) / (1 + years)
    if not is_call:
        volume *= 0.8
    return int(volume), int(volume * (2 + 6 * years) * (1.6 if contract.strike % 10 == 0 else 1))


def _bid_and_ask(price: float, contract: OptionContract, index: int) -> tuple[float, float]:
    """A bid and ask in whole cents. Some positions in the chain get a bad quote."""
    half_spread = max(0.01, 0.01 * price)
    if index % 29 == 0:  # nobody is quoting seriously
        half_spread = 0.6 * price
    # Left over from when the price was far lower. Only where the arbitrage bounds
    # can tell, since a wrong price inside them would bend the demo surface.
    if index % 11 == 0 and 0.5 * price < american_price_bounds(contract, _MARKET).lower:
        price *= 0.5
    return max(round(price - half_spread, 2), 0.0), round(price + half_spread, 2)
