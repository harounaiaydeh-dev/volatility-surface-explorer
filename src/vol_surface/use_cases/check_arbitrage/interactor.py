"""Looks for arbitrage in a ticker's option prices and volatility surface."""

from collections.abc import Callable, Sequence
from datetime import datetime

from vol_surface.domain.arbitrage.arbitrage_check import ArbitrageCheck
from vol_surface.domain.arbitrage.calendar_spread import CalendarCheck
from vol_surface.domain.arbitrage.pairs import by_expiry_and_type
from vol_surface.domain.option import OptionQuote
from vol_surface.use_cases.check_arbitrage.input_boundary import CheckArbitrageInputBoundary
from vol_surface.use_cases.check_arbitrage.input_data import CheckArbitrageInputData
from vol_surface.use_cases.check_arbitrage.output_boundary import CheckArbitrageOutputBoundary
from vol_surface.use_cases.check_arbitrage.output_data import (
    CalendarOutputData,
    CheckArbitrageOutputData,
    PriceOutputData,
    TradeOutputData,
)
from vol_surface.use_cases.filtered_chain import (
    ChainLoadError,
    FilteredChain,
    FilteredChainLoader,
)
from vol_surface.use_cases.surface_builder import SurfaceBuilder


class CheckArbitrageInteractor(CheckArbitrageInputBoundary):
    """Checks only quotes that passed the filters, since stale prices disagree all the time."""

    def __init__(
        self,
        presenter: CheckArbitrageOutputBoundary,
        loader: FilteredChainLoader,
        quote_checks: Sequence[ArbitrageCheck],
        builder: SurfaceBuilder,
        calendar_check: CalendarCheck,
        clock: Callable[[], datetime],
    ) -> None:
        self._presenter = presenter
        self._loader = loader
        self._quote_checks = quote_checks
        self._builder = builder
        self._calendar_check = calendar_check
        self._clock = clock

    def execute(self, input_data: CheckArbitrageInputData) -> None:
        try:
            chain = self._loader.load(input_data.ticker)
        except ChainLoadError as error:
            self._presenter.present_load_failure(error.ticker, error.problem)
            return
        self._presenter.present_success(
            CheckArbitrageOutputData(
                ticker=chain.ticker,
                spot=chain.market.spot,
                rate=chain.market.rate,
                dividend_yield=chain.market.dividend_yield,
                age=self._clock() - chain.fetched_at,
                is_offline_copy=chain.is_offline_copy,
                quotes_checked=len(chain.quotes),
                trades=self._check_quotes(chain.quotes),
                calendar=self._check_surface(chain),
            )
        )

    def _check_quotes(self, quotes: Sequence[OptionQuote]) -> tuple[TradeOutputData, ...]:
        prices = {
            (group[0].expiry, option_type): tuple(
                PriceOutputData(quote.contract.strike, quote.bid, quote.ask) for quote in group
            )
            for option_type, group in by_expiry_and_type(quotes)
        }
        trades = [
            TradeOutputData(
                problem=check.problem,
                expiry=violation.expiry,
                option_type=violation.option_type.value,
                buy_strikes=violation.buy_strikes,
                sell_strike=violation.sell_strike,
                profit=violation.profit,
                prices=prices[violation.expiry, violation.option_type],
            )
            for check in self._quote_checks
            for violation in check.find(quotes)
        ]
        return tuple(sorted(trades, key=lambda trade: trade.expiry))

    def _check_surface(self, chain: FilteredChain) -> tuple[CalendarOutputData, ...] | None:
        surface = self._builder.build(chain).surface
        if surface is None:
            return None
        return tuple(
            CalendarOutputData(
                log_moneyness=violation.log_moneyness,
                near_years=violation.near_years,
                far_years=violation.far_years,
                near_volatility=violation.near_volatility,
                far_volatility=violation.far_volatility,
                term=tuple(surface.term_structure(violation.log_moneyness)),
            )
            for violation in self._calendar_check.find(surface)
        )
