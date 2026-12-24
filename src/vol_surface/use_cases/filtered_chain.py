"""Loads a chain and removes unreliable quotes. Shared by the use cases that need one."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from vol_surface.domain.filters.quote_filter import QuoteFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote
from vol_surface.use_cases.gateways import (
    MarketDataUnavailableError,
    NoOptionsError,
    OptionsChainGateway,
    UnknownTickerError,
)


class LoadProblem(Enum):
    NO_TICKER = "no ticker given"
    UNKNOWN_TICKER = "unknown ticker"
    NO_OPTIONS = "no listed options"
    UNAVAILABLE = "data source unavailable"


class ChainLoadError(Exception):
    def __init__(self, ticker: str, problem: LoadProblem) -> None:
        super().__init__(f"{ticker}: {problem.value}")
        self.ticker = ticker
        self.problem = problem


@dataclass(frozen=True, slots=True)
class FilteredChain:
    ticker: str
    market: MarketInputs
    fetched_at: datetime
    is_offline_copy: bool
    quotes: tuple[OptionQuote, ...]  # those that passed every filter
    removed: Mapping[str, int]  # reason -> number of quotes, only for reasons that applied


class FilteredChainLoader:
    """A quote is counted under the first filter that rejects it, so order matters."""

    def __init__(
        self, gateway: OptionsChainGateway, filters: Sequence[QuoteFilter], rate: float
    ) -> None:
        self._gateway = gateway
        self._filters = filters
        self._rate = rate

    def load(self, text: str) -> FilteredChain:
        """Load the ticker the user typed. Raises ChainLoadError."""
        ticker = text.strip().upper()
        if not ticker:
            raise ChainLoadError(ticker, LoadProblem.NO_TICKER)
        try:
            loaded = self._gateway.load(ticker)
        except UnknownTickerError as error:
            raise ChainLoadError(ticker, LoadProblem.UNKNOWN_TICKER) from error
        except NoOptionsError as error:
            raise ChainLoadError(ticker, LoadProblem.NO_OPTIONS) from error
        except MarketDataUnavailableError as error:
            raise ChainLoadError(ticker, LoadProblem.UNAVAILABLE) from error

        chain = loaded.chain
        market = MarketInputs(chain.spot, self._rate, chain.dividend_yield)
        kept: list[OptionQuote] = []
        removed: Counter[str] = Counter()
        for quote in chain.quotes:
            reason = self._rejection(quote, market)
            if reason is None:
                kept.append(quote)
            else:
                removed[reason] += 1
        return FilteredChain(
            ticker=chain.ticker,
            market=market,
            fetched_at=chain.fetched_at,
            is_offline_copy=loaded.is_offline_copy,
            quotes=tuple(kept),
            removed=dict(removed),
        )

    def _rejection(self, quote: OptionQuote, market: MarketInputs) -> str | None:
        for quote_filter in self._filters:
            if not quote_filter.accepts(quote, market):
                return quote_filter.reason
        return None
