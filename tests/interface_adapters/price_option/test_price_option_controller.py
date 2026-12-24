import pytest

from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.use_cases.price_option.input_boundary import PriceOptionInputBoundary
from vol_surface.use_cases.price_option.input_data import PriceOptionInputData


class FakeInteractor(PriceOptionInputBoundary):
    received: PriceOptionInputData

    def execute(self, input_data: PriceOptionInputData) -> None:
        self.received = input_data


def send(**changes: str) -> PriceOptionInputData:
    form = {
        "spot": "100",
        "strike": " 95.5 ",
        "time_to_expiry": "0.5",
        "rate": "5",
        "dividend_yield": "-1",
        "volatility": "20",
        "option_type": "put",
        "model": "Monte Carlo",
    }
    interactor = FakeInteractor()
    PriceOptionController(interactor).price(**(form | changes))
    return interactor.received


def test_converts_text_and_percentages() -> None:
    assert send() == PriceOptionInputData(100, 95.5, 0.5, 0.05, -0.01, 0.2, "put", "Monte Carlo")


@pytest.mark.parametrize("text", ["", "  ", "abc", "1,5", "5%"])
def test_text_that_is_not_a_number_becomes_none(text: str) -> None:
    received = send(spot=text, volatility=text)
    assert received.spot is None
    assert received.volatility is None
