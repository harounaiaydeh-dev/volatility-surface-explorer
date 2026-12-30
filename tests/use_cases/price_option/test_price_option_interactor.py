import math
from collections.abc import Mapping
from dataclasses import replace

import pytest

from vol_surface.domain.greeks import Greeks
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PriceEstimate, PricingModel
from vol_surface.use_cases.price_option.input_data import PriceOptionInputData
from vol_surface.use_cases.price_option.interactor import PriceOptionInteractor
from vol_surface.use_cases.price_option.output_boundary import PriceOptionOutputBoundary
from vol_surface.use_cases.price_option.output_data import InputProblem, PriceOptionOutputData

VALID = PriceOptionInputData(100, 100, 1, 0.05, 0, 0.2, "call", "exact")


class FakePresenter(PriceOptionOutputBoundary):
    def __init__(self) -> None:
        self.calls: list[object] = []

    def present_success(self, output_data: PriceOptionOutputData) -> None:
        self.calls.append(output_data)

    def present_invalid_input(self, problems: Mapping[str, InputProblem]) -> None:
        self.calls.append(dict(problems))

    def present_calculation_failure(self) -> None:
        self.calls.append("failure")


class StubModel(PricingModel, GreeksCalculator):
    def __init__(self, value: float) -> None:
        self.value = value

    def price(
        self, contract: OptionContract, market: MarketInputs, volatility: float
    ) -> PriceEstimate:
        return PriceEstimate(self.value, 0.5)

    def greeks(self, contract: OptionContract, market: MarketInputs, volatility: float) -> Greeks:
        return Greeks(0.1, 0.2, 0.3, 0.4, 0.5)


def run(input_data: PriceOptionInputData) -> object:
    presenter = FakePresenter()
    models = {"exact": BlackScholes(), "stub": StubModel(7.0), "broken": StubModel(math.nan)}
    PriceOptionInteractor(
        presenter,
        models=models,
        greeks_calculators=models,
    ).execute(input_data)
    assert len(presenter.calls) == 1
    return presenter.calls[0]


@pytest.mark.parametrize(("option_type", "price"), [("call", 10.4506), ("put", 5.5735)])
def test_prices_with_the_chosen_model(option_type: str, price: float) -> None:
    result = run(replace(VALID, option_type=option_type))
    assert isinstance(result, PriceOptionOutputData)
    assert result.price == pytest.approx(price, abs=5e-5)
    assert result.standard_error is None
    assert result.delta == pytest.approx(0.6368 if option_type == "call" else -0.3632, abs=5e-5)


def test_greeks_come_from_the_chosen_model() -> None:
    result = run(replace(VALID, model="stub"))
    assert isinstance(result, PriceOptionOutputData)
    assert (result.price, result.standard_error) == (7.0, 0.5)
    greeks = (result.delta, result.gamma, result.vega, result.theta, result.rho)
    assert greeks == (0.1, 0.2, 0.3, 0.4, 0.5)


def test_every_model_needs_greeks() -> None:
    exact = BlackScholes()
    with pytest.raises(ValueError, match="Greeks"):
        PriceOptionInteractor(FakePresenter(), {"a": exact, "b": exact}, {"a": exact})


@pytest.mark.parametrize("field", ["spot", "strike", "time_to_expiry", "volatility"])
@pytest.mark.parametrize("bad", [0.0, -1.0])
def test_rejects_values_that_must_be_positive(field: str, bad: float) -> None:
    assert run(replace(VALID, **{field: bad})) == {field: InputProblem.NOT_POSITIVE}


@pytest.mark.parametrize(
    "field", ["spot", "strike", "time_to_expiry", "rate", "dividend_yield", "volatility"]
)
@pytest.mark.parametrize("bad", [None, math.nan, math.inf])
def test_rejects_missing_or_non_finite_values(field: str, bad: float | None) -> None:
    assert run(replace(VALID, **{field: bad})) == {field: InputProblem.NOT_A_NUMBER}


def test_reports_every_bad_field_at_once() -> None:
    assert run(replace(VALID, spot=None, strike=-5)) == {
        "spot": InputProblem.NOT_A_NUMBER,
        "strike": InputProblem.NOT_POSITIVE,
    }


def test_accepts_negative_rates() -> None:
    assert isinstance(run(replace(VALID, rate=-0.01)), PriceOptionOutputData)


@pytest.mark.parametrize(
    "changes",
    [
        {"volatility": 1e200},
        {"rate": -1e6},
        {"spot": 1e-300, "strike": 1e300},
        {"model": "broken"},
    ],
)
def test_reports_inputs_too_extreme_to_price(changes: dict[str, float | str]) -> None:
    assert run(replace(VALID, **changes)) == "failure"
