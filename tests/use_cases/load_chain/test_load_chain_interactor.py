from datetime import UTC, date, datetime, timedelta

import pytest

from vol_surface.domain.chain import OptionsChain
from vol_surface.domain.filters.arbitrage_bounds import ArbitrageBoundsFilter
from vol_surface.domain.filters.liquidity import LiquidityFilter
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.use_cases.filtered_chain import FilteredChainLoader, LoadProblem
from vol_surface.use_cases.gateways import (
    LoadedChain,
    MarketDataUnavailableError,
    NoOptionsError,
    OptionsChainGateway,
    UnknownTickerError,
)
from vol_surface.use_cases.load_chain.input_data import LoadChainInputData
from vol_surface.use_cases.load_chain.interactor import LoadChainInteractor
from vol_surface.use_cases.load_chain.output_boundary import LoadChainOutputBoundary
from vol_surface.use_cases.load_chain.output_data import (
    LoadChainOutputData,
    QuoteOutputData,
)

NOW = datetime(2030, 1, 2, 15, 0, tzinfo=UTC)
EXPIRY = date(2031, 1, 17)


def quote(bid: float, ask: float) -> OptionQuote:
    return OptionQuote(OptionContract(100, 1, OptionType.CALL), EXPIRY, bid, ask, 50, 60)


GOOD, NO_BID, NO_BID_AND_ABSURD, ABSURD = quote(9, 10), quote(0, 1), quote(0, 900), quote(400, 410)


class FakeGateway(OptionsChainGateway):
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.asked_for = ""

    def load(self, ticker: str) -> LoadedChain:
        self.asked_for = ticker
        if self.error:
            raise self.error
        quotes = (GOOD, NO_BID, NO_BID_AND_ABSURD, ABSURD)
        fetched_at = NOW - timedelta(hours=3)
        return LoadedChain(OptionsChain(ticker, 100, 0.01, fetched_at, quotes), True)


class FakePresenter(LoadChainOutputBoundary):
    def __init__(self) -> None:
        self.calls: list[object] = []

    def present_success(self, output_data: LoadChainOutputData) -> None:
        self.calls.append(output_data)

    def present_failure(self, ticker: str, problem: LoadProblem) -> None:
        self.calls.append((ticker, problem))


def run(ticker: str, gateway: FakeGateway) -> object:
    presenter = FakePresenter()
    filters = [LiquidityFilter(), ArbitrageBoundsFilter()]
    loader = FilteredChainLoader(gateway, filters, rate=0.04)
    LoadChainInteractor(presenter, loader, lambda: NOW).execute(LoadChainInputData(ticker))
    assert len(presenter.calls) == 1
    return presenter.calls[0]


def test_filters_quotes_and_counts_each_removal_once() -> None:
    gateway = FakeGateway()
    result = run(" aapl ", gateway)
    assert gateway.asked_for == "AAPL"
    assert result == LoadChainOutputData(
        ticker="AAPL",
        spot=100,
        rate=0.04,
        dividend_yield=0.01,
        age=timedelta(hours=3),
        is_offline_copy=True,
        quotes=(QuoteOutputData(EXPIRY, 1, 100, "call", 9, 10, 50, 60),),
        removed={LiquidityFilter().reason: 2, ArbitrageBoundsFilter().reason: 1},
    )


def test_blank_ticker_is_not_looked_up() -> None:
    gateway = FakeGateway()
    assert run("  ", gateway) == ("", LoadProblem.NO_TICKER)
    assert gateway.asked_for == ""


@pytest.mark.parametrize(
    ("error", "problem"),
    [
        (UnknownTickerError(), LoadProblem.UNKNOWN_TICKER),
        (NoOptionsError(), LoadProblem.NO_OPTIONS),
        (MarketDataUnavailableError(), LoadProblem.UNAVAILABLE),
    ],
)
def test_reports_gateway_errors(error: Exception, problem: LoadProblem) -> None:
    assert run("AAPL", FakeGateway(error)) == ("AAPL", problem)
