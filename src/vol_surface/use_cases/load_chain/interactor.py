"""Loads an options chain and removes unreliable quotes."""

from collections import Counter
from collections.abc import Callable, Sequence
from datetime import datetime

from vol_surface.domain.filters.quote_filter import QuoteFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote
from vol_surface.use_cases.gateways import (
    MarketDataUnavailableError,
    NoOptionsError,
    OptionsChainGateway,
    UnknownTickerError,
)
from vol_surface.use_cases.load_chain.input_boundary import LoadChainInputBoundary
from vol_surface.use_cases.load_chain.input_data import LoadChainInputData
from vol_surface.use_cases.load_chain.output_boundary import LoadChainOutputBoundary
from vol_surface.use_cases.load_chain.output_data import (
    LoadChainOutputData,
    LoadChainProblem,
    QuoteOutputData,
)


class LoadChainInteractor(LoadChainInputBoundary):
    """A quote is counted under the first filter that rejects it, so order matters."""

    def __init__(
        self,
        presenter: LoadChainOutputBoundary,
        gateway: OptionsChainGateway,
        filters: Sequence[QuoteFilter],
        rate: float,
        clock: Callable[[], datetime],
    ) -> None:
        self._presenter = presenter
        self._gateway = gateway
        self._filters = filters
        self._rate = rate
        self._clock = clock

    def execute(self, input_data: LoadChainInputData) -> None:
        ticker = input_data.ticker.strip().upper()
        if not ticker:
            self._presenter.present_failure(ticker, LoadChainProblem.NO_TICKER)
            return
        try:
            loaded = self._gateway.load(ticker)
        except UnknownTickerError:
            self._presenter.present_failure(ticker, LoadChainProblem.UNKNOWN_TICKER)
            return
        except NoOptionsError:
            self._presenter.present_failure(ticker, LoadChainProblem.NO_OPTIONS)
            return
        except MarketDataUnavailableError:
            self._presenter.present_failure(ticker, LoadChainProblem.UNAVAILABLE)
            return

        chain = loaded.chain
        market = MarketInputs(chain.spot, self._rate, chain.dividend_yield)
        kept: list[QuoteOutputData] = []
        removed: Counter[str] = Counter()
        for quote in chain.quotes:
            reason = self._rejection(quote, market)
            if reason is None:
                kept.append(_to_output(quote))
            else:
                removed[reason] += 1

        self._presenter.present_success(
            LoadChainOutputData(
                ticker=chain.ticker,
                spot=chain.spot,
                rate=self._rate,
                dividend_yield=chain.dividend_yield,
                age=self._clock() - chain.fetched_at,
                is_offline_copy=loaded.is_offline_copy,
                quotes=tuple(kept),
                removed=dict(removed),
            )
        )

    def _rejection(self, quote: OptionQuote, market: MarketInputs) -> str | None:
        for quote_filter in self._filters:
            if not quote_filter.accepts(quote, market):
                return quote_filter.reason
        return None


def _to_output(quote: OptionQuote) -> QuoteOutputData:
    return QuoteOutputData(
        expiry=quote.expiry,
        strike=quote.contract.strike,
        option_type=quote.contract.option_type.value,
        bid=quote.bid,
        ask=quote.ask,
        volume=quote.volume,
        open_interest=quote.open_interest,
    )
