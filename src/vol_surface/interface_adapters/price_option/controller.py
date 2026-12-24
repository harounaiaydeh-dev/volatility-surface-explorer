"""Turns the pricing form's text into a use case request."""

from vol_surface.use_cases.price_option.input_boundary import PriceOptionInputBoundary
from vol_surface.use_cases.price_option.input_data import PriceOptionInputData


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def _percentage(text: str) -> float | None:
    value = _number(text)
    return None if value is None else value / 100


class PriceOptionController:
    def __init__(self, interactor: PriceOptionInputBoundary) -> None:
        self._interactor = interactor

    def price(
        self,
        *,
        spot: str,
        strike: str,
        time_to_expiry: str,
        rate: str,
        dividend_yield: str,
        volatility: str,
        option_type: str,
        model: str,
    ) -> None:
        """Rate, dividend yield and volatility are percentages: "5" means 5%."""
        self._interactor.execute(
            PriceOptionInputData(
                spot=_number(spot),
                strike=_number(strike),
                time_to_expiry=_number(time_to_expiry),
                rate=_percentage(rate),
                dividend_yield=_percentage(dividend_yield),
                volatility=_percentage(volatility),
                option_type=option_type,
                model=model,
            )
        )
