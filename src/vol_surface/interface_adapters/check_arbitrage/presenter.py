"""Puts arbitrage findings into words for the arbitrage screen."""

import math
from collections.abc import Sequence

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
    FindingChart,
    FindingState,
    MarkState,
    PointState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.check_arbitrage.output_boundary import CheckArbitrageOutputBoundary
from vol_surface.use_cases.check_arbitrage.output_data import (
    CalendarOutputData,
    CheckArbitrageOutputData,
    PriceOutputData,
    TradeOutputData,
)
from vol_surface.use_cases.filtered_chain import LoadProblem

_NEIGHBOURS = 4  # strikes to show on either side of those in a trade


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


def _around(prices: Sequence[PriceOutputData], strikes: Sequence[float]) -> list[PriceOutputData]:
    """The prices near the trade. Among all of them, the gap can be too small to see."""
    used = [index for index, price in enumerate(prices) if price.strike in strikes]
    return list(prices[max(min(used) - _NEIGHBOURS, 0) : max(used) + _NEIGHBOURS + 1])


def _trade_finding(trade: TradeOutputData) -> FindingState:
    """Whatever the check, the bid is above a fair limit, by exactly the profit."""
    asks = {price.strike: price.ask for price in trade.prices}
    bids = {price.strike: price.bid for price in trade.prices}
    kind, sell = trade.option_type, trade.sell_strike
    bid = bids[sell]
    return FindingState(
        amount=f"{trade.profit:,.2f}",
        unit="per share",
        title=_capitalise(trade.problem),
        place=f"{format_date(trade.expiry)}, {kind}s",
        explanation=(
            f"{_action(trade)}. Going by what you buy, the {_strike(sell)} "
            f"{kind} should sell for at most {bid - trade.profit:,.2f}, "
            f"but its bid is {bid:,.2f}. The difference of {trade.profit:,.2f} per share "
            "would be a certain profit, but it often means that a quote is out of date."
        ),
        note=(
            f"{_action(trade)}. If these prices were real, you could not lose money on this "
            "trade. That almost never lasts, so it usually means that a quote is out of date."
        ),
        chart=FindingChart(
            axis=f"Strike of the {kind}",
            points=tuple(
                PointState(
                    price.strike,
                    (price.bid + price.ask) / 2,
                    (
                        f"Strike {price.strike:,.2f}",
                        f"{price.bid:,.2f} bid, {price.ask:,.2f} ask",
                    ),
                )
                for price in _around(trade.prices, (*trade.buy_strikes, sell))
                if price.strike != sell
            ),
            compared=tuple(
                MarkState(strike, asks[strike], f"Buy the {_strike(strike)} at {asks[strike]:,.2f}")
                for strike in trade.buy_strikes
            ),
            wrong=MarkState(sell, bid, f"Sell the {_strike(sell)} {kind} at {bid:,.2f}"),
            wrong_by=f"{trade.profit:,.2f} more than it should be",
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


_CALENDAR_PROBLEM = "A smaller move is expected by a later date"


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
    place = _place(finding.log_moneyness)
    reason = "The longer period contains the shorter one, so it should never be less."
    return FindingState(
        amount=f"{near - far:.1f}",
        unit="points too low",
        title=_CALENDAR_PROBLEM,
        place=f"{_period(finding)}, {place}",
        explanation=(
            f"For strikes {place}, options expect a move of about "
            f"{near:.1f}% within {finding.near_years:.2f} years, but only {far:.1f}% within "
            f"{finding.far_years:.2f} years. {reason} This is a warning sign, not a trade."
        ),
        note=(
            f"The move that options expect, for strikes {place}. {reason} "
            "This is a warning sign, not a trade."
        ),
        chart=FindingChart(
            axis="Years to expiry",
            points=tuple(
                PointState(
                    years,
                    _expected_move(years, volatility),
                    (
                        f"{_expected_move(years, volatility):.1f}% move",
                        f"{years:.2f} years to expiry",
                    ),
                )
                for years, volatility in finding.term
                if not math.isclose(years, finding.far_years)
            ),
            compared=(
                MarkState(
                    finding.near_years, near, f"{near:.1f}% within {finding.near_years:.2f} years"
                ),
            ),
            wrong=MarkState(
                finding.far_years, far, f"Only {far:.1f}% within {finding.far_years:.2f} years"
            ),
            wrong_by=f"{near - far:.1f} points less than it should be",
            limit=near,
        ),
    )


def _facts(output_data: CheckArbitrageOutputData) -> tuple[Fact, ...]:
    return (
        *market_facts(
            output_data.ticker,
            output_data.spot,
            output_data.rate,
            output_data.dividend_yield,
        ),
        Fact("Quotes checked", f"{output_data.quotes_checked:,}"),
    )


def _title(output_data: CheckArbitrageOutputData) -> str:
    if not output_data.quotes_checked:  # "no problems" would sound like good news
        return "There was nothing to check"
    found = len(output_data.trades) + len(output_data.calendar or ())
    return f"{f'{found:,}' if found else 'No'} pricing problem{'' if found == 1 else 's'} found"


def _detail(output_data: CheckArbitrageOutputData) -> str:
    if not output_data.quotes_checked:
        return f"No quotes passed the filters. {MARKET_CLOSED_HINT}"
    parts = []
    if not output_data.trades and not output_data.calendar:
        parts.append("None of the prices contradict each other.")
    if output_data.calendar is None:
        parts.append("There were too few quotes for a surface, so expiries were not compared.")
    return " ".join(parts)


class CheckArbitragePresenter(CheckArbitrageOutputBoundary):
    def __init__(self, view_model: ViewModel[CheckArbitrageState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: CheckArbitrageOutputData) -> None:
        # The largest first. The ones on the surface come last, because they are not trades.
        trades = sorted(output_data.trades, key=lambda trade: trade.profit, reverse=True)
        self._view_model.update(
            CheckArbitrageState(
                facts=_facts(output_data),
                notice=describe_age(output_data.age, output_data.is_offline_copy),
                title=_title(output_data),
                detail=_detail(output_data),
                rows=(
                    *(_trade_row(trade) for trade in trades),
                    *(_calendar_row(finding) for finding in output_data.calendar or ()),
                ),
                findings=(
                    *(_trade_finding(trade) for trade in trades),
                    *(_calendar_finding(finding) for finding in output_data.calendar or ()),
                ),
            )
        )

    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(
            CheckArbitrageState(error=LOAD_MESSAGES[problem].format(ticker=ticker))
        )
