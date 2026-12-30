"""Contract tests every gateway must pass, then tests of each gateway's own behaviour."""

import math
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest
from yfinance.exceptions import YFRateLimitError, YFTickerMissingError

from vol_surface.data_access.cached_gateway import CachedGateway
from vol_surface.data_access.demo_gateway import DemoGateway, demo_volatility
from vol_surface.data_access.expiry import years_to_expiry
from vol_surface.data_access.sqlite_chain_cache import SqliteChainCache
from vol_surface.data_access.yfinance_gateway import YFinanceGateway
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.bounds import american_price_bounds
from vol_surface.domain.solvers.bisection import BisectionSolver
from vol_surface.use_cases.gateways import (
    LoadedChain,
    MarketDataUnavailableError,
    NoOptionsError,
    OptionsChainGateway,
    UnknownTickerError,
)

NOW = datetime(2030, 1, 2, 15, 0, tzinfo=UTC)


def clock() -> datetime:
    return NOW


class FakeTicker:
    """Mimics the parts of yfinance.Ticker the gateway uses, including its quirks."""

    def __init__(self, ticker: str) -> None:
        self.ticker = ticker

    def history(self, period: str, auto_adjust: bool) -> pd.DataFrame:
        if self.ticker == "MISSING":
            raise YFTickerMissingError(self.ticker, "no price data found")
        if self.ticker == "EMPTY":
            return pd.DataFrame()
        if self.ticker == "OFFLINE":
            raise ConnectionError
        if self.ticker == "LIMITED":
            raise YFRateLimitError
        return pd.DataFrame({"Close": [98.0, 100.0, math.nan], "Dividends": [0.5, 1.5, 0.0]})

    @property
    def options(self) -> tuple[str, ...]:
        # The first has already expired and the last has no data.
        return () if self.ticker == "NOOPT" else ("2030-01-01", "2030-01-18", "2030-02-15")

    def option_chain(self, expiry: str) -> Any:
        if expiry == "2030-02-15":
            return SimpleNamespace(calls=None, puts=None)
        table = pd.DataFrame(
            {
                "strike": [95.0, 100.0],
                "bid": [6.0, math.nan],
                "ask": [6.2, 3.1],
                "volume": [12.0, math.nan],
                "openInterest": [40, 7],
            }
        )
        return SimpleNamespace(calls=table, puts=table.head(1))


def yahoo() -> YFinanceGateway:
    return YFinanceGateway(clock, FakeTicker)


# --- Every gateway


class Case:
    def __init__(self, build: Callable[[Path], OptionsChainGateway], good: str, bad: str) -> None:
        self.build, self.good, self.bad = build, good, bad


CASES = {
    "demo": Case(lambda _: DemoGateway(clock), "DEMO", "NOPE"),
    "yfinance": Case(lambda _: yahoo(), "AAPL", "MISSING"),
    "cached": Case(
        lambda folder: CachedGateway(
            DemoGateway(clock), SqliteChainCache(folder / "c.sqlite"), timedelta(0), clock
        ),
        "DEMO",
        "NOPE",
    ),
}
every_gateway = pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())


@every_gateway
def test_returns_unexpired_quotes(case: Case, tmp_path: Path) -> None:
    loaded = case.build(tmp_path).load(case.good)
    chain = loaded.chain
    assert not loaded.is_offline_copy
    assert (chain.ticker, chain.spot, chain.fetched_at) == (case.good, 100, NOW)
    assert {quote.contract.option_type for quote in chain.quotes} == set(OptionType)
    for quote in chain.quotes:
        assert quote.expiry > NOW.date()
        assert quote.contract.time_to_expiry == years_to_expiry(quote.expiry, NOW)


@every_gateway
def test_reports_unknown_tickers_and_missing_options(case: Case, tmp_path: Path) -> None:
    gateway = case.build(tmp_path)
    with pytest.raises(UnknownTickerError):
        gateway.load(case.bad)
    with pytest.raises(NoOptionsError):
        gateway.load("NOOPT")


# --- Expiry


@pytest.mark.parametrize(("month", "close_utc"), [(1, 21), (7, 20)])
def test_options_expire_at_the_new_york_close_all_year(month: int, close_utc: int) -> None:
    close = datetime(2030, month, 18, close_utc, tzinfo=UTC)
    assert years_to_expiry(close.date(), close) == 0
    assert years_to_expiry(close.date(), close - timedelta(days=365)) == pytest.approx(1)


# --- Yahoo Finance


def test_yahoo_rows_are_converted_and_gaps_become_zero() -> None:
    chain = yahoo().load("AAPL").chain
    assert chain.dividend_yield == pytest.approx(0.02)
    assert len(chain.quotes) == 3
    first, gaps, put = chain.quotes
    assert (first.contract.strike, first.bid, first.ask) == (95, 6.0, 6.2)
    assert (first.volume, first.open_interest, first.expiry) == (12, 40, date(2030, 1, 18))
    assert (gaps.bid, gaps.ask, gaps.volume) == (0, 3.1, 0)
    assert put.contract.option_type is OptionType.PUT


def test_yahoo_empty_history_means_unknown_ticker() -> None:
    with pytest.raises(UnknownTickerError):
        yahoo().load("EMPTY")


@pytest.mark.parametrize("ticker", ["OFFLINE", "LIMITED"])
def test_yahoo_failures_are_reported_as_unavailable(ticker: str) -> None:
    with pytest.raises(MarketDataUnavailableError):
        yahoo().load(ticker)


# --- Demo


def test_demo_prices_imply_the_demo_volatility() -> None:
    chain = DemoGateway(clock).load("DEMO").chain
    solver = BisectionSolver(BinomialTree(200), 1e-6, american_price_bounds)
    market = MarketInputs(chain.spot, 0.04, chain.dividend_yield)
    at_the_money = [
        quote for quote in chain.quotes if quote.contract.strike == 100 and quote.mid > 1
    ]
    close = [
        solver.solve(quote.contract, market, quote.mid)
        == pytest.approx(demo_volatility(100, quote.contract.time_to_expiry), abs=0.005)
        for quote in at_the_money
    ]
    assert sum(close) >= 0.8 * len(close)  # the rest are deliberately bad quotes


def test_demo_calls_and_puts_trade_at_different_strikes() -> None:
    chain = DemoGateway(clock).load("DEMO").chain
    first = min(quote.expiry for quote in chain.quotes)
    busiest = {
        option_type: max(
            (
                quote
                for quote in chain.quotes
                if quote.expiry == first and quote.contract.option_type is option_type
            ),
            key=lambda quote: quote.volume,
        ).contract.strike
        for option_type in OptionType
    }
    assert busiest[OptionType.PUT] < chain.spot < busiest[OptionType.CALL]


# --- Cache


class SwitchableGateway(OptionsChainGateway):
    def __init__(self) -> None:
        self.error: Exception | None = None
        self.calls = 0

    def load(self, ticker: str) -> LoadedChain:
        self.calls += 1
        if self.error:
            raise self.error
        return DemoGateway(clock).load(ticker)


class CacheSetup:
    def __init__(self, folder: Path) -> None:
        self.now = NOW
        self.source = SwitchableGateway()
        self.gateway = CachedGateway(
            self.source,
            SqliteChainCache(folder / "new folder" / "c.sqlite"),
            timedelta(minutes=15),
            lambda: self.now,
        )


@pytest.fixture
def cached(tmp_path: Path) -> CacheSetup:
    return CacheSetup(tmp_path)


def test_recent_chain_is_reused_unchanged(cached: CacheSetup) -> None:
    first = cached.gateway.load("DEMO")
    cached.now += timedelta(minutes=15)
    assert cached.gateway.load("DEMO") == first
    assert cached.source.calls == 1


def test_old_chain_is_fetched_again(cached: CacheSetup) -> None:
    cached.gateway.load("DEMO")
    cached.now += timedelta(minutes=16)
    cached.gateway.load("DEMO")
    assert cached.source.calls == 2


def test_old_chain_is_used_when_the_source_is_unavailable(cached: CacheSetup) -> None:
    first = cached.gateway.load("DEMO")
    cached.now += timedelta(days=2)
    cached.source.error = MarketDataUnavailableError()
    assert cached.gateway.load("DEMO") == LoadedChain(first.chain, is_offline_copy=True)


def test_unavailable_without_saved_data_is_an_error(cached: CacheSetup) -> None:
    cached.source.error = MarketDataUnavailableError()
    with pytest.raises(MarketDataUnavailableError):
        cached.gateway.load("DEMO")


def test_other_errors_do_not_fall_back_to_saved_data(cached: CacheSetup) -> None:
    cached.gateway.load("DEMO")
    cached.now += timedelta(days=2)
    cached.source.error = UnknownTickerError()
    with pytest.raises(UnknownTickerError):
        cached.gateway.load("DEMO")


def test_simultaneous_requests_share_one_download(tmp_path: Path) -> None:
    downloads: list[str] = []

    class SlowGateway(OptionsChainGateway):
        def load(self, ticker: str) -> LoadedChain:
            downloads.append(ticker)
            time.sleep(0.1)  # long enough for the other requests to arrive
            return DemoGateway(clock).load(ticker)

    cache = SqliteChainCache(tmp_path / "chains.sqlite")
    gateway = CachedGateway(SlowGateway(), cache, timedelta(minutes=15), clock)
    with ThreadPoolExecutor() as pool:
        loaded = list(pool.map(gateway.load, ["DEMO"] * 3))
    assert downloads == ["DEMO"]
    assert loaded[0] == loaded[1] == loaded[2]


def test_broken_cache_file_acts_like_an_empty_cache(tmp_path: Path) -> None:
    path = tmp_path / "c.sqlite"
    path.write_text("this is not a database" * 100)
    cache = SqliteChainCache(path)
    cache.put(DemoGateway(clock).load("DEMO").chain)
    assert cache.get("DEMO") is None
