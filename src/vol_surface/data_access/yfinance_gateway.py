"""Live options chains from Yahoo Finance, through the unofficial yfinance library."""

import math
from collections.abc import Callable, Iterator
from datetime import date, datetime
from typing import Any

import yfinance as yf
from yfinance.exceptions import YFTickerMissingError

from vol_surface.data_access.expiry import years_to_expiry
from vol_surface.domain.chain import OptionsChain
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.use_cases.gateways import (
    LoadedChain,
    MarketDataError,
    MarketDataUnavailableError,
    NoOptionsError,
    OptionsChainGateway,
    UnknownTickerError,
)

# By default yfinance logs some errors and returns empty data, which would make a
# lost connection look like an unknown ticker.
yf.config.debug.hide_exceptions = False


class YFinanceGateway(OptionsChainGateway):
    """Makes one request per expiry, so tickers with many expiries take several seconds."""

    def __init__(
        self, clock: Callable[[], datetime], ticker_factory: Callable[[str], Any] = yf.Ticker
    ) -> None:
        self._clock = clock
        self._ticker_factory = ticker_factory

    def load(self, ticker: str) -> LoadedChain:
        try:
            return LoadedChain(self._fetch(ticker))
        except MarketDataError:
            raise
        except YFTickerMissingError as error:
            raise UnknownTickerError(ticker) from error
        except Exception as error:
            # yfinance documents no set of errors: connection, rate limit and changed
            # response format failures all arrive as different types.
            raise MarketDataUnavailableError(f"could not load {ticker}: {error}") from error

    def _fetch(self, ticker: str) -> OptionsChain:
        source = self._ticker_factory(ticker)
        history = source.history(period="1y", auto_adjust=False)
        if history.empty or (closes := history["Close"].dropna()).empty:
            raise UnknownTickerError(ticker)
        spot = float(closes.iloc[-1])

        expiries = source.options
        if not expiries:
            raise NoOptionsError(ticker)

        now = self._clock()
        quotes: list[OptionQuote] = []
        for text in expiries:
            expiry = date.fromisoformat(text)
            years = years_to_expiry(expiry, now)
            if years <= 0:
                continue
            tables = source.option_chain(text)
            quotes.extend(_quotes(tables.calls, OptionType.CALL, expiry, years))
            quotes.extend(_quotes(tables.puts, OptionType.PUT, expiry, years))
        if not quotes:
            raise NoOptionsError(ticker)

        return OptionsChain(
            ticker=ticker,
            spot=spot,
            # What the last year's dividends would yield at today's price.
            dividend_yield=float(history["Dividends"].sum()) / spot,
            fetched_at=now,
            quotes=tuple(quotes),
        )


def _quotes(
    table: Any, option_type: OptionType, expiry: date, years: float
) -> Iterator[OptionQuote]:
    if table is None:  # yfinance's way of saying the expiry has no data
        return
    columns = ("strike", "bid", "ask", "volume", "openInterest")
    for strike, bid, ask, volume, open_interest in zip(
        *(table[column] for column in columns), strict=True
    ):
        yield OptionQuote(
            contract=OptionContract(float(strike), years, option_type),
            expiry=expiry,
            bid=_or_zero(bid),
            ask=_or_zero(ask),
            volume=int(_or_zero(volume)),
            open_interest=int(_or_zero(open_interest)),
        )


def _or_zero(value: Any) -> float:
    """Yahoo leaves a cell empty (NaN) when there is no bid, ask or trading."""
    number = float(value)
    return number if math.isfinite(number) else 0.0
