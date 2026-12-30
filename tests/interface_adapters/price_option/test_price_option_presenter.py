from dataclasses import replace

from vol_surface.interface_adapters.price_option.presenter import PriceOptionPresenter
from vol_surface.interface_adapters.price_option.state import (
    GreekState,
    PriceOptionState,
    ValueState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.price_option.output_data import (
    InputProblem,
    PriceOptionOutputData,
    ValuePoint,
)

OUTPUT = PriceOptionOutputData(
    spot=100,
    price=1234.56789,
    standard_error=None,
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
            GreekState("Delta", "+0.6368", "if the stock rises 1.00"),
            GreekState("Gamma", "+0.018762", "added to delta by that"),
            GreekState("Vega", "+0.3752", "if volatility rises 1 point"),
            GreekState("Theta", "-0.0176", "for each day that passes"),
            GreekState("Rho", "+0.5323", "if interest rises 1 point"),
        ),
    )


def test_shows_the_standard_error() -> None:
    presenter, view_model = setup()
    presenter.present_success(replace(OUTPUT, standard_error=0.04677))
    assert view_model.state.standard_error == "± 0.0468 standard error"


def test_never_shows_negative_zero() -> None:
    presenter, view_model = setup()
    presenter.present_success(replace(OUTPUT, delta=-1e-9))
    assert view_model.state.greeks[0].value == "0.0000"


def test_passes_on_the_values_for_the_chart() -> None:
    presenter, view_model = setup()
    points = (ValuePoint(90, 4, 0), ValuePoint(110, 15, 10))
    presenter.present_success(replace(OUTPUT, values=points))
    assert view_model.state.values == ValueState((90, 110), (4, 15), (0, 10), 100, 1234.56789)


def test_errors_replace_the_previous_result() -> None:
    presenter, view_model = setup()
    presenter.present_success(OUTPUT)
    presenter.present_invalid_input({"spot": InputProblem.NOT_POSITIVE})
    assert view_model.state == PriceOptionState(field_errors={"spot": "Must be above zero"})
    presenter.present_calculation_failure()
    assert view_model.state.error
    assert not view_model.state.field_errors


def test_observers_are_told_about_each_update() -> None:
    presenter, view_model = setup()
    seen: list[PriceOptionState] = []
    view_model.subscribe(seen.append)
    presenter.present_success(OUTPUT)
    assert seen == [view_model.state]
