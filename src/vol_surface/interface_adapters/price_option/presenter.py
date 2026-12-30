"""Formats price option results for the pricing screen."""

from collections.abc import Mapping

from vol_surface.interface_adapters.price_option.state import (
    GreekState,
    PriceOptionState,
    ValueState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.price_option.output_boundary import PriceOptionOutputBoundary
from vol_surface.use_cases.price_option.output_data import InputProblem, PriceOptionOutputData

MESSAGES = {
    InputProblem.NOT_A_NUMBER: "Enter a number",
    InputProblem.NOT_POSITIVE: "Must be above zero",
}


def _format(value: float, decimals: int = 4) -> str:
    # Adding 0.0 turns a rounded -0.0 into 0.0, so it is not shown as "-0.0000".
    return f"{round(value, decimals) + 0.0:,.{decimals}f}"


def _change(value: float, decimals: int = 4) -> str:
    """With a plus sign if it is positive, because it is a change in the price."""
    text = _format(value, decimals)
    return f"+{text}" if round(value, decimals) > 0 else text


def _values(output_data: PriceOptionOutputData) -> ValueState | None:
    points = output_data.values
    if not points:
        return None
    return ValueState(
        spots=tuple(point.spot for point in points),
        today=tuple(point.today for point in points),
        at_expiry=tuple(point.at_expiry for point in points),
        spot=output_data.spot,
        price=output_data.price,
    )


class PriceOptionPresenter(PriceOptionOutputBoundary):
    def __init__(self, view_model: ViewModel[PriceOptionState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: PriceOptionOutputData) -> None:
        error = output_data.standard_error
        self._view_model.update(
            PriceOptionState(
                price=_format(output_data.price),
                standard_error="" if error is None else f"± {_format(error)} standard error",
                # Scaled from raw derivatives to the units traders quote.
                greeks=(
                    GreekState("Delta", _change(output_data.delta), "if the stock rises 1.00"),
                    GreekState("Gamma", _change(output_data.gamma, 6), "added to delta by that"),
                    GreekState(
                        "Vega", _change(output_data.vega / 100), "if volatility rises 1 point"
                    ),
                    GreekState(
                        "Theta", _change(output_data.theta / 365), "for each day that passes"
                    ),
                    GreekState("Rho", _change(output_data.rho / 100), "if interest rises 1 point"),
                ),
                values=_values(output_data),
            )
        )

    def present_invalid_input(self, problems: Mapping[str, InputProblem]) -> None:
        self._view_model.update(
            PriceOptionState(
                field_errors={field: MESSAGES[problem] for field, problem in problems.items()}
            )
        )

    def present_calculation_failure(self) -> None:
        self._view_model.update(
            PriceOptionState(error="These inputs are too extreme to price. Try less extreme ones.")
        )
