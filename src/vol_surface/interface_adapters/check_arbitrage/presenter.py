"""Puts arbitrage findings into words for the arbitrage screen."""

import math

from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    MARKET_CLOSED_HINT,
    Fact,
    describe_age,
    format_date,
    market_facts,
)
from vol_surface.interface_adapters.check_arbitrage.state import (
    CheckArbitrageState,
    FindingState,
    MoveChart,
    PriceChart,
)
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


def _capitalise(text: str) -> str:
    return text[0].upper() + text[1:]


def _action(trade: TradeOutputData) -> str:
    kind = trade.option_type
    if len(trade.buy_strikes) == 1:
        buy = f"the {_strike(trade.buy_strikes[0])} {kind}"
    else:
        strikes = " and ".join(_strike(strike) for strike in trade.buy_strikes)
        buy = f"a blend of the {strikes} {kind}s"
    return f"Buy {buy}, sell the {_strike(trade.sell_strike)} {kind}"


def _trade_row(trade: TradeOutputData) -> tuple[str, ...]:
    return (
        trade.expiry.isoformat(),
        _capitalise(trade.problem),
        _action(trade),
        f"{trade.profit:,.2f}",
    )


def _trade_finding(trade: TradeOutputData) -> FindingState:
    """Whatever the check, the bid is above a fair limit, by exactly the profit."""
    asks = {price.strike: price.ask for price in trade.prices}
    bids = {price.strike: price.bid for price in trade.prices}
    bid = bids[trade.sell_strike]
    return FindingState(
        title=_capitalise(trade.problem),
        summary=f"{format_date(trade.expiry)}, {trade.profit:,.2f} per share",
        explanation=(
            f"{_action(trade)}. Going by what you buy, the {_strike(trade.sell_strike)} "
            f"{trade.option_type} should sell for at most {bid - trade.profit:,.2f}, "
            f"but its bid is {bid:,.2f}. The difference of {trade.profit:,.2f} per share "
            "would be a certain profit, but it often means that a quote is out of date."
        ),
        chart=PriceChart(
            strikes=tuple(asks),
            bids=tuple(bids.values()),
            asks=tuple(asks.values()),
            buys=tuple((strike, asks[strike]) for strike in trade.buy_strikes),
            sell=(trade.sell_strike, bid),
            limit=bid - trade.profit,
        ),
    )


def _place(log_moneyness: float) -> str:
    distance = math.exp(log_moneyness) - 1  # of the strike from the forward price
    if abs(distance) < 0.005:
        return "at the forward price"
    return f"{abs(distance):.0%} {'above' if distance > 0 else 'below'} the forward price"


def _period(finding: CalendarOutputData) -> str:
    return f"{finding.near_years:.2f} to {finding.far_years:.2f} years"


_CALENDAR_PROBLEM = "Total variance falls as expiry gets longer"


def _calendar_row(finding: CalendarOutputData) -> tuple[str, ...]:
    return (
        _period(finding),
        _CALENDAR_PROBLEM,
        f"Volatility goes from {finding.near_volatility:.1%} to {finding.far_volatility:.1%} "
        f"for strikes {_place(finding.log_moneyness)}",
        "",  # a warning sign on the surface, not a trade
    )


def _expected_move(years: float, volatility: float) -> float:
    """One standard deviation of the price by then, in percent. Its square is total variance."""
    return 100 * volatility * math.sqrt(years)


def _calendar_finding(finding: CalendarOutputData) -> FindingState:
    near = _expected_move(finding.near_years, finding.near_volatility)
    far = _expected_move(finding.far_years, finding.far_volatility)
    return FindingState(
        title=_CALENDAR_PROBLEM,
        summary=f"{_period(finding)}, {_place(finding.log_moneyness)}",
        explanation=(
            f"For strikes {_place(finding.log_moneyness)}, options expect a move of about "
            f"{near:.1f}% within {finding.near_years:.2f} years, but only {far:.1f}% within "
            f"{finding.far_years:.2f} years. The longer period contains the shorter one, so it "
            "should never be less. This is a warning sign, not a trade."
        ),
        chart=MoveChart(
            years=tuple(years for years, _ in finding.term),
            moves=tuple(_expected_move(*point) for point in finding.term),
            near=(finding.near_years, near),
            far=(finding.far_years, far),
        ),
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
                findings=(
                    *(_trade_finding(trade) for trade in output_data.trades),
                    *(_calendar_finding(finding) for finding in output_data.calendar or ()),
                ),
            )
        )

    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(
            CheckArbitrageState(error=LOAD_MESSAGES[problem].format(ticker=ticker))
        )
