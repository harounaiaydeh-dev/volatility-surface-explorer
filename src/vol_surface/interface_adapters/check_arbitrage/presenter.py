"""Puts arbitrage findings into words for the arbitrage screen."""

import math

from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    MARKET_CLOSED_HINT,
    Fact,
    describe_age,
    market_facts,
)
from vol_surface.interface_adapters.check_arbitrage.state import CheckArbitrageState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.check_arbitrage.output_boundary import CheckArbitrageOutputBoundary
from vol_surface.use_cases.check_arbitrage.output_data import (
    CalendarOutputData,
    CheckArbitrageOutputData,
    TradeOutputData,
)
from vol_surface.use_cases.filtered_chain import LoadProblem


def _strike(value: float) -> str:
    """The strike without needless zeros: 100, 102.5 or 1,250."""
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _trade_row(trade: TradeOutputData) -> tuple[str, ...]:
    kind = trade.option_type
    if len(trade.buy_strikes) == 1:
        buy = f"the {_strike(trade.buy_strikes[0])} {kind}"
    else:
        strikes = " and ".join(_strike(strike) for strike in trade.buy_strikes)
        buy = f"a blend of the {strikes} {kind}s"
    return (
        trade.expiry.isoformat(),
        trade.problem[0].upper() + trade.problem[1:],
        f"Buy {buy}, sell the {_strike(trade.sell_strike)} {kind}",
        f"{trade.profit:,.2f}",
    )


def _calendar_row(finding: CalendarOutputData) -> tuple[str, ...]:
    distance = math.exp(finding.log_moneyness) - 1  # of the strike from the forward price
    if abs(distance) < 0.005:
        place = "at the forward price"
    else:
        place = f"{abs(distance):.0%} {'above' if distance > 0 else 'below'} the forward price"
    return (
        f"{finding.near_years:.2f} to {finding.far_years:.2f} years",
        "Total variance falls as expiry gets longer",
        f"Volatility goes from {finding.near_volatility:.1%} to {finding.far_volatility:.1%} "
        f"for strikes {place}",
        "",  # a warning sign on the surface, not a trade
    )


def _facts(output_data: CheckArbitrageOutputData) -> tuple[Fact, ...]:
    facts = (
        *market_facts(
            output_data.ticker,
            output_data.spot,
            output_data.rate,
            output_data.dividend_yield,
        ),
        Fact("Quotes checked", f"{output_data.quotes_checked:,}"),
    )
    if not output_data.quotes_checked:  # "0 problems" would sound like good news
        return facts
    found = len(output_data.trades) + len(output_data.calendar or ())
    return (*facts, Fact("Problems found", f"{found:,}"))


def _detail(output_data: CheckArbitrageOutputData) -> str:
    if not output_data.quotes_checked:
        return f"No quotes passed the filters, so there was nothing to check. {MARKET_CLOSED_HINT}"
    parts = []
    if not output_data.trades and not output_data.calendar:
        parts.append("No arbitrage found.")
    if output_data.calendar is None:
        parts.append("There were too few quotes for a surface, so expiries were not compared.")
    return " ".join(parts)


class CheckArbitragePresenter(CheckArbitrageOutputBoundary):
    def __init__(self, view_model: ViewModel[CheckArbitrageState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: CheckArbitrageOutputData) -> None:
        self._view_model.update(
            CheckArbitrageState(
                facts=_facts(output_data),
                notice=describe_age(output_data.age, output_data.is_offline_copy),
                detail=_detail(output_data),
                rows=(
                    *(_trade_row(trade) for trade in output_data.trades),
                    *(_calendar_row(finding) for finding in output_data.calendar or ()),
                ),
            )
        )

    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(
            CheckArbitrageState(error=LOAD_MESSAGES[problem].format(ticker=ticker))
        )
