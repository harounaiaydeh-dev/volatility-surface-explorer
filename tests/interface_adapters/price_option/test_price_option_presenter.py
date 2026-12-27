from dataclasses import replace

from vol_surface.interface_adapters.price_option.presenter import PriceOptionPresenter
from vol_surface.interface_adapters.price_option.state import GreekState, PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.price_option.output_data import InputProblem, PriceOptionOutputData

OUTPUT = PriceOptionOutputData(
    model="A",
    price=1234.56789,
    standard_error=None,
    greeks_model="A",
    delta=0.63683,
    gamma=0.0187620,
    vega=37.524,
    theta=-6.41403,
    rho=53.2325,
)


def setup() -> tuple[PriceOptionPresenter, ViewModel[PriceOptionState]]:
    view_model = ViewModel(PriceOptionState())
    return PriceOptionPresenter(view_model), view_model


def test_formats_results_in_quoted_units() -> None:
    presenter, view_model = setup()
    presenter.present_success(OUTPUT)
    assert view_model.state == PriceOptionState(
        price="1,234.5679",
        greeks=(
            GreekState("Delta", "0.6368", "Price change per 1.00 of spot"),
            GreekState("Gamma", "0.018762", "Delta change per 1.00 of spot"),
            GreekState("Vega", "0.3752", "Price change per 1% volatility"),
            GreekState("Theta", "-0.0176", "Price change per day"),
            GreekState("Rho", "0.5323", "Price change per 1% rate"),
        ),
    )


def test_shows_standard_error_and_where_greeks_came_from() -> None:
    presenter, view_model = setup()
    presenter.present_success(replace(OUTPUT, standard_error=0.04677, greeks_model="B"))
    assert view_model.state.standard_error == "± 0.0468 standard error"
    assert "from B" in view_model.state.greeks_note


def test_never_shows_negative_zero() -> None:
    presenter, view_model = setup()
    presenter.present_success(replace(OUTPUT, delta=-1e-9))
    assert view_model.state.greeks[0].value == "0.0000"


def test_errors_replace_the_previous_result() -> None:
    presenter, view_model = setup()
    presenter.present_success(OUTPUT)
    presenter.present_invalid_input({"spot": InputProblem.NOT_POSITIVE})
    assert view_model.state == PriceOptionState(field_errors={"spot": "Must be greater than zero"})
    presenter.present_calculation_failure()
    assert view_model.state.error
    assert not view_model.state.field_errors


def test_observers_are_told_about_each_update() -> None:
    presenter, view_model = setup()
    seen: list[PriceOptionState] = []
    view_model.subscribe(seen.append)
    presenter.present_success(OUTPUT)
    assert seen == [view_model.state]
