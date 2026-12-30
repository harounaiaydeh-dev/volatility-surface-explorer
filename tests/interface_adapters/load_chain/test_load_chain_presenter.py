from dataclasses import replace
from datetime import date, timedelta

import pytest

from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.interface_adapters.load_chain.presenter import LoadChainPresenter
from vol_surface.interface_adapters.load_chain.state import (
    COLUMNS,
    BalanceState,
    ExpiryState,
    LoadChainState,
    QuoteState,
    StrikeState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.filtered_chain import LoadProblem
from vol_surface.use_cases.load_chain.output_data import (
    LoadChainOutputData,
    QuoteOutputData,
)

OUTPUT = LoadChainOutputData(
    ticker="ABC",
    spot=1234.5,
    rate=0.04,
    dividend_yield=0.0125,
    age=timedelta(seconds=5),
    is_offline_copy=False,
    quotes=(QuoteOutputData(date(2030, 1, 18), 0.5, 1200, "put", 9.5, 10, 1500, 0),),
    removed={"too odd": 2, "too old": 1},
)


def present(output: LoadChainOutputData) -> LoadChainState:
    view_model = ViewModel(LoadChainState())
    LoadChainPresenter(view_model).present_success(output)
    return view_model.state


def test_formats_a_chain() -> None:
    state = present(OUTPUT)
    assert state == LoadChainState(
        facts=(
            Fact("Ticker", "ABC"),
            Fact("Spot price", "1,234.50"),
            Fact("Assumed rate", "4.00%"),
            Fact("Dividend yield", "1.25%"),
            Fact("Quotes kept", "1 of 4"),
        ),
        detail="Left out: 2 too odd, 1 too old.",
        spot=1234.5,
        expiries=(
            ExpiryState(
                label="18 Jan 2030",
                years=0.5,
                strikes=(
                    StrikeState(
                        1200,
                        put=QuoteState(1500, 0, "Put: 9.50 bid, 10.00 ask, 1,500 traded, 0 open"),
                    ),
                ),
                rows=(("Put", "1,200.00", "9.50", "10.00", "1,500", "0"),),
                volume=BalanceState("Only puts, no calls", 0, 1500),
                open_interest=BalanceState("No contracts are open", 0, 0),
            ),
        ),
    )
    assert len(state.expiries[0].rows[0]) == len(COLUMNS)


def test_groups_quotes_by_expiry_and_strike() -> None:
    near, far = date(2030, 1, 18), date(2030, 2, 15)
    quotes = (
        QuoteOutputData(far, 0.6, 90, "call", 1, 2, 5, 6),
        QuoteOutputData(near, 0.5, 110, "put", 1, 2, 3, 4),
        QuoteOutputData(near, 0.5, 100, "put", 1, 2, 7, 8),
        QuoteOutputData(near, 0.5, 110, "call", 1, 2, 9, 10),
    )
    expiries = present(replace(OUTPUT, quotes=quotes)).expiries
    assert [expiry.label for expiry in expiries] == ["18 Jan 2030", "15 Feb 2030"]
    assert [expiry.years for expiry in expiries] == [0.5, 0.6]
    assert [len(expiry.rows) for expiry in expiries] == [3, 1]
    first, second = expiries[0].strikes
    assert (first.strike, first.call) == (100, None)
    assert first.put is not None and first.put.open_interest == 8
    assert second.call is not None and second.call.volume == 9
    assert second.put is not None and second.put.volume == 3


@pytest.mark.parametrize(
    ("calls", "puts", "title"),
    [
        (5970, 5661, "Calls and puts are almost level"),
        (100, 100, "Calls and puts are almost level"),
        (100, 127, "27% more puts than calls"),
        (203, 100, "Twice as many calls as puts"),
        (100, 240, "2.4 times as many puts as calls"),
        (300, 100, "3 times as many calls as puts"),
        (99_800, 10, "9,980 times as many calls as puts"),
        (7, 0, "Only calls, no puts"),
        (0, 0, "Nothing has been traded"),
    ],
)
def test_says_which_type_is_traded_more(calls: int, puts: int, title: str) -> None:
    day = date(2030, 1, 18)
    quotes = (
        QuoteOutputData(day, 0.5, 100, "call", 1, 2, calls - calls // 3, 0),
        QuoteOutputData(day, 0.5, 110, "call", 1, 2, calls // 3, 0),
        QuoteOutputData(day, 0.5, 100, "put", 1, 2, puts, 0),
    )
    (expiry,) = present(replace(OUTPUT, quotes=quotes)).expiries
    assert expiry.volume == BalanceState(title, calls, puts)


@pytest.mark.parametrize(
    ("age", "text"),
    [
        (timedelta(seconds=59), ""),
        (timedelta(minutes=1), "Showing data saved 1 minute ago."),
        (timedelta(minutes=119), "Showing data saved 1 hour ago."),
        (timedelta(days=3, hours=5), "Showing data saved 3 days ago."),
    ],
)
def test_tells_the_user_how_old_the_data_is(age: timedelta, text: str) -> None:
    assert present(replace(OUTPUT, age=age)).notice == text


def test_offline_copy_is_always_announced() -> None:
    assert "Could not reach" in present(replace(OUTPUT, is_offline_copy=True)).notice


def test_explains_an_empty_result() -> None:
    detail = present(replace(OUTPUT, quotes=())).detail
    assert detail.startswith("Left out: 2 too odd")
    assert "market is closed" in detail


def test_says_nothing_when_nothing_was_left_out() -> None:
    assert present(replace(OUTPUT, removed={})).detail == ""


@pytest.mark.parametrize("problem", LoadProblem)
def test_every_problem_has_a_message(problem: LoadProblem) -> None:
    view_model = ViewModel(LoadChainState())
    LoadChainPresenter(view_model).present_failure("XYZ", problem)
    assert view_model.state.error
    assert "{" not in view_model.state.error
