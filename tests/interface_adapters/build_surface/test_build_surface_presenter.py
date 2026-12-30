import math
from dataclasses import replace
from datetime import date, timedelta

import pytest

from vol_surface.interface_adapters.build_surface.presenter import BuildSurfacePresenter
from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState, OutlookState
from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.build_surface.output_data import (
    BuildSurfaceOutputData,
    OutlookOutputData,
    QuoteUsage,
    SmileOutputData,
    SurfaceOutputData,
)
from vol_surface.use_cases.filtered_chain import LoadProblem

USAGE = QuoteUsage(used=1200, left_out={"too odd": 2, "too old": 1})


def setup() -> tuple[BuildSurfacePresenter, ViewModel[BuildSurfaceState]]:
    view_model = ViewModel(BuildSurfaceState())
    return BuildSurfacePresenter(view_model), view_model


def present(*smiles: SmileOutputData) -> BuildSurfaceState:
    presenter, view_model = setup()
    presenter.present_success(
        BuildSurfaceOutputData(
            ticker="ABC",
            spot=50,
            rate=0.04,
            dividend_yield=0,
            age=timedelta(hours=2),
            is_offline_copy=False,
            usage=USAGE,
            surface=SurfaceOutputData((-0.1, 0.1), (0.5, 1), ((0.25, None), (0.5, 0.75)), (50, 60)),
            smiles=smiles,
        )
    )
    return view_model.state


SMILE = SmileOutputData(date(2030, 1, 18), 0.5, 50, (45, 55), (0.25, 0.5), None)


def test_formats_a_surface_in_percentages() -> None:
    state = present(SMILE)
    assert state.facts[:2] == (Fact("Ticker", "ABC"), Fact("Spot price", "50.00"))
    assert state.facts[-1] == Fact("Quotes used", "1,200 of 1,203")
    assert state.notice == "Showing data saved 2 hours ago."
    assert state.detail == "Left out: 2 too odd, 1 too old."
    assert state.surface is not None
    assert state.surface.volatilities == ((25, None), (50, 75))
    # Log-moneyness is ln(K / F), so the strike is F * e^m.
    assert state.surface.strikes[1] == pytest.approx((60 * math.exp(-0.1), 60 * math.exp(0.1)))
    smile = state.smiles[0]
    assert (smile.label, smile.years, smile.volatilities) == ("18 Jan 2030", 0.5, (25, 50))
    assert smile.log_moneyness == pytest.approx((math.log(0.9), math.log(1.1)))


def test_puts_the_outlook_into_words() -> None:
    (smile,) = present(replace(SMILE, outlook=OutlookOutputData(0.375, 38.123, 64.5))).smiles
    assert smile.outlook == OutlookState(37.5, 38.123, 64.5)
    assert "18 Jan 2030 imply a volatility of 37.5%" in smile.volatility_text
    assert "between 38.12 and 64.50" in smile.range_text


@pytest.mark.parametrize(
    ("volatilities", "title"),
    [
        ((0.30, 0.25, 0.22, 0.20, 0.19, 0.19), "Low strikes have the highest volatility"),
        ((0.19, 0.19, 0.20, 0.22, 0.25, 0.30), "High strikes have the highest volatility"),
        ((0.30, 0.20, 0.295), "The lowest and highest strikes have the most volatility"),
        ((0.20, 0.30, 0.20), "Strikes in the middle have the highest volatility"),
        ((0.200, 0.205, 0.201), "Volatility is much the same at every strike"),
        ((0.30, 0.20), "Low strikes have the highest volatility"),
    ],
)
def test_says_what_stands_out_about_a_smile(volatilities: tuple[float, ...], title: str) -> None:
    strikes = tuple(range(40, 40 + len(volatilities)))
    (smile,) = present(replace(SMILE, strikes=strikes, volatilities=volatilities)).smiles
    assert smile.title == title


@pytest.mark.parametrize(
    ("volatilities", "title"),
    [
        ((0.2, 0.25), "Volatility is higher for later dates"),
        ((0.25, 0.2), "Volatility is lower for later dates"),
        ((0.2, 0.205), "Volatility hardly depends on the date"),
        ((0.2, 0.3, 0.205), "Volatility goes up and down from date to date"),
        ((0.2,), "There are too few dates to compare"),
    ],
)
def test_says_how_volatility_changes_with_the_date(
    volatilities: tuple[float, ...], title: str
) -> None:
    smiles = [replace(SMILE, outlook=OutlookOutputData(value, 40, 60)) for value in volatilities]
    assert present(SMILE, *smiles).term_title == title


def test_says_why_an_expiry_has_no_outlook() -> None:
    (smile,) = present(SMILE).smiles
    assert smile.outlook is None
    assert "one side" in smile.volatility_text
    assert "one side" in smile.range_text


def test_too_little_data_still_says_what_was_left_out() -> None:
    presenter, view_model = setup()
    presenter.present_too_little_data("ABC", USAGE)
    assert "too few" in view_model.state.error
    assert "too odd" in view_model.state.detail
    assert view_model.state.surface is None


@pytest.mark.parametrize("problem", LoadProblem)
def test_load_failures_are_explained(problem: LoadProblem) -> None:
    presenter, view_model = setup()
    presenter.present_load_failure("XYZ", problem)
    assert view_model.state.error
