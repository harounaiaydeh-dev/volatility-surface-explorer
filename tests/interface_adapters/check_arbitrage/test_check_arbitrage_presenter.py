from dataclasses import replace
from datetime import date, timedelta

import pytest

from vol_surface.interface_adapters.check_arbitrage.presenter import CheckArbitragePresenter
from vol_surface.interface_adapters.check_arbitrage.state import COLUMNS, CheckArbitrageState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.check_arbitrage.output_data import (
    CalendarOutputData,
    CheckArbitrageOutputData,
    TradeOutputData,
)
from vol_surface.use_cases.filtered_chain import LoadProblem

PAIR = TradeOutputData("priced too high", date(2030, 1, 18), "call", (1100,), 1112.5, 1.984)
BLEND = TradeOutputData("priced too high", date(2030, 1, 18), "put", (100, 110), 105, 1)
DIP = CalendarOutputData(0.0953, 0.25, 0.5, 0.4, 0.2)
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
    assert state.result == "Found 3 problems in 1,200 quotes."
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


@pytest.mark.parametrize(
    ("log_moneyness", "place"),
    [(0.001, "at the forward price"), (-0.2231, "20% below the forward price")],
)
def test_places_calendar_findings_by_strike(log_moneyness: float, place: str) -> None:
    finding = replace(DIP, log_moneyness=log_moneyness)
    assert present(replace(CLEAN, calendar=(finding,))).rows[0][2].endswith(place)


def test_finding_nothing_is_a_normal_result() -> None:
    state = present(CLEAN)
    assert state.summary.startswith("ABC at 100.00")
    assert state.result == "No arbitrage found in 1,200 quotes."
    assert not state.rows
    assert not state.error


def test_one_finding_is_singular() -> None:
    assert present(replace(CLEAN, trades=(PAIR,))).result == "Found 1 problem in 1,200 quotes."


def test_says_when_the_surface_was_not_checked() -> None:
    assert "not compared" in present(replace(CLEAN, calendar=None)).result


def test_checking_no_quotes_is_not_a_clean_result() -> None:
    result = present(replace(CLEAN, quotes_checked=0, calendar=None)).result
    assert "No arbitrage found" not in result
    assert "nothing to check" in result


@pytest.mark.parametrize("problem", LoadProblem)
def test_load_failures_are_explained(problem: LoadProblem) -> None:
    view_model = ViewModel(CheckArbitrageState())
    CheckArbitragePresenter(view_model).present_load_failure("XYZ", problem)
    assert view_model.state.error
    assert "{" not in view_model.state.error
