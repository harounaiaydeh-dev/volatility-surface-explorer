from datetime import UTC, date, datetime, timedelta

import pytest

from vol_surface.data_access.scipy_interpolator import ScipyInterpolator
from vol_surface.domain.arbitrage.butterfly import ButterflyCheck
from vol_surface.domain.arbitrage.calendar_spread import CalendarCheck
from vol_surface.domain.arbitrage.spread_width import SpreadWidthCheck
from vol_surface.domain.arbitrage.strike_order import StrikeOrderCheck
from vol_surface.domain.chain import OptionsChain
from vol_surface.domain.filters.liquidity import LiquidityFilter
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.solvers.bisection import BisectionSolver
from vol_surface.use_cases.check_arbitrage.input_data import CheckArbitrageInputData
from vol_surface.use_cases.check_arbitrage.interactor import CheckArbitrageInteractor
from vol_surface.use_cases.check_arbitrage.output_boundary import CheckArbitrageOutputBoundary
from vol_surface.use_cases.check_arbitrage.output_data import (
    CheckArbitrageOutputData,
    PriceOutputData,
    TradeOutputData,
)
from vol_surface.use_cases.filtered_chain import FilteredChainLoader, LoadProblem
from vol_surface.use_cases.gateways import LoadedChain, OptionsChainGateway, UnknownTickerError
from vol_surface.use_cases.solve_implied_vol.interactor import SolveImpliedVolInteractor
from vol_surface.use_cases.surface_builder import SurfaceBuilder

NOW = datetime(2030, 1, 2, 15, 0, tzinfo=UTC)
CALL = OptionType.CALL
MARKET = MarketInputs(100, 0.05)


def expiry(days: int) -> date:
    return date(2030, 1, 2) + timedelta(days=days)


def quote(days: int, strike: float, price: float, open_interest: int = 50) -> OptionQuote:
    contract = OptionContract(strike, days / 365, CALL)
    return OptionQuote(contract, expiry(days), price - 0.01, price + 0.01, 0, open_interest)


def smile(days: int, volatility: float) -> list[OptionQuote]:
    """Fairly priced options, with calls and puts at every strike."""
    quotes = []
    for option_type in OptionType:
        for strike in (90, 95, 100, 105, 110):
            contract = OptionContract(strike, days / 365, option_type)
            price = BlackScholes().price(contract, MARKET, volatility).value
            quotes.append(OptionQuote(contract, expiry(days), price - 0.01, price + 0.01, 50, 50))
    return quotes


class FakeGateway(OptionsChainGateway):
    def __init__(self, quotes: list[OptionQuote]) -> None:
        self.quotes = tuple(quotes)

    def load(self, ticker: str) -> LoadedChain:
        if ticker != "ABC":
            raise UnknownTickerError
        fetched_at = NOW - timedelta(hours=1)
        return LoadedChain(OptionsChain(ticker, 100, 0.0, fetched_at, self.quotes), True)


class FakePresenter(CheckArbitrageOutputBoundary):
    def __init__(self) -> None:
        self.calls: list[object] = []

    def present_success(self, output_data: CheckArbitrageOutputData) -> None:
        self.calls.append(output_data)

    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None:
        self.calls.append((ticker, problem))


def run(quotes: list[OptionQuote], ticker: str = "abc") -> object:
    presenter = FakePresenter()
    CheckArbitrageInteractor(
        presenter=presenter,
        loader=FilteredChainLoader(FakeGateway(quotes), [LiquidityFilter()], rate=0.05),
        quote_checks=[StrikeOrderCheck(), SpreadWidthCheck(), ButterflyCheck()],
        builder=SurfaceBuilder(
            SolveImpliedVolInteractor(BisectionSolver(BlackScholes())), ScipyInterpolator()
        ),
        calendar_check=CalendarCheck(),
        clock=lambda: NOW,
    ).execute(CheckArbitrageInputData(ticker))
    assert len(presenter.calls) == 1
    return presenter.calls[0]


def check(quotes: list[OptionQuote]) -> CheckArbitrageOutputData:
    result = run(quotes)
    assert isinstance(result, CheckArbitrageOutputData)
    return result


def test_fair_prices_have_nothing_to_report() -> None:
    assert check(smile(100, 0.2) + smile(200, 0.2)) == CheckArbitrageOutputData(
        ticker="ABC",
        spot=100,
        rate=0.05,
        dividend_yield=0,
        age=timedelta(hours=1),
        is_offline_copy=True,
        quotes_checked=20,
        trades=(),
        calendar=(),
    )


def test_reports_trades_from_every_check_in_order_of_expiry() -> None:
    result = check(
        [
            *(quote(300, 100, 5), quote(300, 110, 7)),  # dearer than a lower strike
            *(quote(200, 100, 15), quote(200, 110, 3)),  # 12 apart, strikes 10 apart
            *(quote(100, 100, 10), quote(100, 105, 8), quote(100, 110, 4)),  # average is 7
        ]
    )
    assert [(t.problem, t.expiry, t.buy_strikes, t.sell_strike) for t in result.trades] == [
        (ButterflyCheck().problem, expiry(100), (100, 110), 105),
        (SpreadWidthCheck().problem, expiry(200), (110,), 100),
        (StrikeOrderCheck().problem, expiry(300), (100,), 110),
    ]
    assert result.trades[2] == TradeOutputData(
        problem=StrikeOrderCheck().problem,
        expiry=expiry(300),
        option_type="call",
        buy_strikes=(100,),
        sell_strike=110,
        profit=pytest.approx(1.98),
        prices=(PriceOutputData(100, 4.99, 5.01), PriceOutputData(110, 6.99, 7.01)),
    )


def test_calls_and_puts_are_not_mixed() -> None:
    put = OptionQuote(OptionContract(105, 300 / 365, OptionType.PUT), expiry(300), 8, 9, 0, 50)
    (trade,) = check([quote(300, 110, 7), put, quote(300, 100, 5), quote(200, 90, 20)]).trades
    assert [price.strike for price in trade.prices] == [100, 110]


def test_quotes_the_filters_reject_are_not_checked() -> None:
    result = check([quote(300, 100, 5), quote(300, 110, 7, open_interest=0)])
    assert result.quotes_checked == 1
    assert result.trades == ()


def test_reports_total_variance_that_falls_on_the_surface() -> None:
    result = check(smile(100, 0.5) + smile(200, 0.2))
    assert result.trades == ()  # each expiry is fine on its own
    assert result.calendar is not None
    (violation,) = result.calendar
    assert violation.near_years == pytest.approx(100 / 365)
    assert violation.far_years == pytest.approx(200 / 365)
    assert violation.near_volatility == pytest.approx(0.5, abs=0.01)
    assert violation.far_volatility == pytest.approx(0.2, abs=0.01)
    term = dict(violation.term)
    assert term[violation.near_years] == violation.near_volatility
    assert term[violation.far_years] == violation.far_volatility


def test_prices_are_still_checked_when_there_is_no_surface() -> None:
    result = check([quote(300, 100, 5), quote(300, 110, 7)])
    assert result.calendar is None
    assert len(result.trades) == 1


def test_reports_load_problems() -> None:
    assert run([], "nope") == ("NOPE", LoadProblem.UNKNOWN_TICKER)
