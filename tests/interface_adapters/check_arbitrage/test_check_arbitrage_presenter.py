from dataclasses import replace
from datetime import date, timedelta

import pytest

from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.interface_adapters.check_arbitrage.presenter import CheckArbitragePresenter
from vol_surface.interface_adapters.check_arbitrage.state import (
    COLUMNS,
    CheckArbitrageState,
    FindingChart,
    MarkState,
    PointState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.check_arbitrage.output_data import (
    CalendarOutputData,
    CheckArbitrageOutputData,
    PriceOutputData,
    TradeOutputData,
)
from vol_surface.use_cases.filtered_chain import LoadProblem

PAIR = TradeOutputData(
    "priced too high",
    date(2030, 1, 18),
    "call",
    (1100,),
    1112.5,
    1.984,
    (
        PriceOutputData(1090, 60, 61),
        PriceOutputData(1100, 50, 51),
        PriceOutputData(1112.5, 52.984, 54),
    ),
)
BLEND = TradeOutputData(
    "priced too high",
    date(2030, 1, 18),
    "put",
    (100, 110),
    105,
    1,
    (PriceOutputData(100, 3, 4), PriceOutputData(105, 8, 9), PriceOutputData(110, 9, 10)),
)
DIP = CalendarOutputData(0.0953, 0.25, 0.5, 0.4, 0.2, ((0.25, 0.4), (0.5, 0.2), (1.0, 0.3)))
CLEAN = CheckArbitrageOutputData(
    ticker="ABC",
    spot=100,
    rate=0.04,
    dividend_yield=0,
    age=timedelta(0),
    is_offline_copy=False,
    quotes_checked=1200,
    trades=(),
    calendar=(),
)


def present(output: CheckArbitrageOutputData) -> CheckArbitrageState:
    view_model = ViewModel(CheckArbitrageState())
    CheckArbitragePresenter(view_model).present_success(output)
    return view_model.state


def test_describes_each_kind_of_finding() -> None:
    state = present(replace(CLEAN, trades=(PAIR, BLEND), calendar=(DIP,)))
    assert state.facts[-1] == Fact("Quotes checked", "1,200")
    assert state.title == "3 pricing problems found"
    assert not state.detail
    assert state.rows == (
        (
            "2030-01-18",
            "Priced too high",
            "Buy the 1,100 call, sell the 1,112.5 call",
            "1.98",
        ),
        (
            "2030-01-18",
            "Priced too high",
            "Buy a blend of the 100 and 110 puts, sell the 105 put",
            "1.00",
        ),
        (
            "0.25 to 0.50 years",
            "A smaller move is expected by a later date",
            "Volatility goes from 40.0% to 20.0% for strikes 10% above the forward price",
            "",
        ),
    )
    assert all(len(row) == len(COLUMNS) for row in state.rows)


def test_charts_the_price_that_is_too_high() -> None:
    pair, blend = present(replace(CLEAN, trades=(PAIR, BLEND))).findings
    assert (pair.amount, pair.unit) == ("1.98", "per share")
    assert (pair.title, pair.place) == ("Priced too high", "18 Jan 2030, calls")
    assert "at most 51.00, but its bid is 52.98" in pair.explanation
    assert pair.note.startswith("Buy the 1,100 call, sell the 1,112.5 call.")
    assert pair.chart == FindingChart(
        axis="Strike of the call",
        points=(
            PointState(1090, 60.5, ("Strike 1,090.00", "60.00 bid, 61.00 ask")),
            PointState(1100, 50.5, ("Strike 1,100.00", "50.00 bid, 51.00 ask")),
        ),
        compared=(MarkState(1100, 51, "Buy the 1,100 at 51.00"),),
        wrong=MarkState(1112.5, 52.984, "Sell the 1,112.5 call at 52.98"),
        wrong_by="1.98 more than it should be",
        limit=pytest.approx(51),
    )
    assert [(mark.x, mark.y) for mark in blend.chart.compared] == [(100, 4), (110, 10)]
    assert blend.chart.limit == 7  # halfway between them


def test_charts_only_the_strikes_around_the_trade() -> None:
    prices = tuple(PriceOutputData(strike, 10, 11) for strike in range(100, 200, 5))
    trade = replace(PAIR, buy_strikes=(140,), sell_strike=145, prices=prices)
    (finding,) = present(replace(CLEAN, trades=(trade,))).findings
    strikes = [point.x for point in finding.chart.points]
    assert strikes == [120, 125, 130, 135, 140, 150, 155, 160, 165]  # and 145 is the wrong one


def test_the_largest_trade_comes_first() -> None:
    small, large = replace(PAIR, profit=0.5), replace(PAIR, profit=12)
    state = present(replace(CLEAN, trades=(small, PAIR, large), calendar=(DIP,)))
    assert [finding.amount for finding in state.findings] == ["12.00", "1.98", "0.50", "5.9"]
    assert [row[-1] for row in state.rows] == ["12.00", "1.98", "0.50", ""]


def test_charts_the_expected_move_that_falls() -> None:
    (finding,) = present(replace(CLEAN, calendar=(DIP,))).findings
    assert (finding.amount, finding.unit) == ("5.9", "points too low")
    assert finding.place == "0.25 to 0.50 years, 10% above the forward price"
    assert "20.0% within 0.25 years, but only 14.1% within 0.50 years" in finding.explanation
    assert "not a trade" in finding.note
    chart = finding.chart
    assert [point.x for point in chart.points] == [0.25, 1.0]
    assert [point.y for point in chart.points] == pytest.approx([20, 30])
    assert chart.points[1].reading == ("30.0% move", "1.00 years to expiry")
    assert (chart.wrong.x, chart.wrong.y) == pytest.approx((0.5, 14.142), abs=0.001)
    assert chart.wrong.text == "Only 14.1% within 0.50 years"
    assert chart.limit == pytest.approx(20)


@pytest.mark.parametrize(
    ("log_moneyness", "place"),
    [(0.001, "at the forward price"), (-0.2231, "20% below the forward price")],
)
def test_places_calendar_findings_by_strike(log_moneyness: float, place: str) -> None:
    finding = replace(DIP, log_moneyness=log_moneyness)
    assert present(replace(CLEAN, calendar=(finding,))).rows[0][2].endswith(place)


def test_finding_nothing_is_a_normal_result() -> None:
    state = present(CLEAN)
    assert state.title == "No pricing problems found"
    assert state.detail == "None of the prices contradict each other."
    assert not state.rows
    assert not state.error


def test_says_when_the_surface_was_not_checked() -> None:
    assert "not compared" in present(replace(CLEAN, calendar=None)).detail


def test_checking_no_quotes_is_not_a_clean_result() -> None:
    state = present(replace(CLEAN, quotes_checked=0, calendar=None))
    assert state.title == "There was nothing to check"
    assert "market is closed" in state.detail


def test_counts_one_problem_as_one() -> None:
    assert present(replace(CLEAN, trades=(PAIR,))).title == "1 pricing problem found"


@pytest.mark.parametrize("problem", LoadProblem)
def test_load_failures_are_explained(problem: LoadProblem) -> None:
    view_model = ViewModel(CheckArbitrageState())
    CheckArbitragePresenter(view_model).present_load_failure("XYZ", problem)
    assert view_model.state.error
    assert "{" not in view_model.state.error
