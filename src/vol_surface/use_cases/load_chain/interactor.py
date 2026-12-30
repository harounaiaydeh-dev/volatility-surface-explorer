"""Loads an options chain and removes unreliable quotes."""

from collections.abc import Callable
from datetime import datetime

from vol_surface.domain.option import OptionQuote
from vol_surface.use_cases.filtered_chain import ChainLoadError, FilteredChainLoader
from vol_surface.use_cases.load_chain.input_boundary import LoadChainInputBoundary
from vol_surface.use_cases.load_chain.input_data import LoadChainInputData
from vol_surface.use_cases.load_chain.output_boundary import LoadChainOutputBoundary
from vol_surface.use_cases.load_chain.output_data import LoadChainOutputData, QuoteOutputData


class LoadChainInteractor(LoadChainInputBoundary):
    def __init__(
        self,
        presenter: LoadChainOutputBoundary,
        loader: FilteredChainLoader,
        clock: Callable[[], datetime],
    ) -> None:
        self._presenter = presenter
        self._loader = loader
        self._clock = clock

    def execute(self, input_data: LoadChainInputData) -> None:
        try:
            chain = self._loader.load(input_data.ticker)
        except ChainLoadError as error:
            self._presenter.present_failure(error.ticker, error.problem)
            return
        self._presenter.present_success(
            LoadChainOutputData(
                ticker=chain.ticker,
                spot=chain.market.spot,
                rate=chain.market.rate,
                dividend_yield=chain.market.dividend_yield,
                age=self._clock() - chain.fetched_at,
                is_offline_copy=chain.is_offline_copy,
                quotes=tuple(_to_output(quote) for quote in chain.quotes),
                removed=chain.removed,
            )
        )


def _to_output(quote: OptionQuote) -> QuoteOutputData:
    return QuoteOutputData(
        expiry=quote.expiry,
        years=quote.contract.time_to_expiry,
        strike=quote.contract.strike,
        option_type=quote.contract.option_type.value,
        bid=quote.bid,
        ask=quote.ask,
        volume=quote.volume,
        open_interest=quote.open_interest,
    )
