from dataclasses import replace
from datetime import date, timedelta

import pytest

from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.interface_adapters.check_arbitrage.presenter import CheckArbitragePresenter
from vol_surface.interface_adapters.check_arbitrage.state import (
    COLUMNS,
    CheckArbitrageState,
    MoveChart,
    PriceChart,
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
    assert state.facts[-2:] == (Fact("Quotes checked", "1,200"), Fact("Problems found", "3"))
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
            "Total variance falls as expiry gets longer",
            "Volatility goes from 40.0% to 20.0% for strikes 10% above the forward price",
            "",
        ),
    )
    assert all(len(row) == len(COLUMNS) for row in state.rows)


def test_charts_the_price_that_is_too_high() -> None:
    pair, blend = present(replace(CLEAN, trades=(PAIR, BLEND))).findings
    assert (pair.title, pair.summary) == ("Priced too high", "18 Jan 2030, 1.98 per share")
    assert "at most 51.00, but its bid is 52.98" in pair.explanation
    assert pair.chart == PriceChart(
        strikes=(1090, 1100, 1112.5),
        bids=(60, 50, 52.984),
        asks=(61, 51, 54),
        buys=((1100, 51),),
        sell=(1112.5, 52.984),
        limit=pytest.approx(51),
    )
    assert isinstance(blend.chart, PriceChart)
    assert blend.chart.buys == ((100, 4), (110, 10))
    assert blend.chart.limit == 7  # halfway between them


def test_charts_the_expected_move_that_falls() -> None:
    (finding,) = present(replace(CLEAN, calendar=(DIP,))).findings
    assert finding.summary == "0.25 to 0.50 years, 10% above the forward price"
    assert "20.0% within 0.25 years, but only 14.1% within 0.50 years" in finding.explanation
    assert finding.chart == MoveChart(
        years=(0.25, 0.5, 1.0),
        moves=pytest.approx((20, 14.142, 30), abs=0.001),
        near=pytest.approx((0.25, 20)),
        far=pytest.approx((0.5, 14.142), abs=0.001),
    )


@pytest.mark.parametrize(
    ("log_moneyness", "place"),
    [(0.001, "at the forward price"), (-0.2231, "20% below the forward price")],
)
def test_places_calendar_findings_by_strike(log_moneyness: float, place: str) -> None:
    finding = replace(DIP, log_moneyness=log_moneyness)
    assert present(replace(CLEAN, calendar=(finding,))).rows[0][2].endswith(place)


def test_finding_nothing_is_a_normal_result() -> None:
    state = present(CLEAN)
    assert state.facts[-1] == Fact("Problems found", "0")
    assert state.detail == "No arbitrage found."
    assert not state.rows
    assert not state.error


def test_says_when_the_surface_was_not_checked() -> None:
    assert "not compared" in present(replace(CLEAN, calendar=None)).detail


def test_checking_no_quotes_is_not_a_clean_result() -> None:
    state = present(replace(CLEAN, quotes_checked=0, calendar=None))
    assert "No arbitrage found" not in state.detail
    assert "nothing to check" in state.detail
    assert "Problems found" not in {fact.name for fact in state.facts}


@pytest.mark.parametrize("problem", LoadProblem)
def test_load_failures_are_explained(problem: LoadProblem) -> None:
    view_model = ViewModel(CheckArbitrageState())
    CheckArbitragePresenter(view_model).present_load_failure("XYZ", problem)
    assert view_model.state.error
    assert "{" not in view_model.state.error
