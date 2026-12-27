"""Formats price option results for the pricing screen."""

from collections.abc import Mapping

from vol_surface.interface_adapters.price_option.state import GreekState, PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.price_option.output_boundary import PriceOptionOutputBoundary
from vol_surface.use_cases.price_option.output_data import InputProblem, PriceOptionOutputData

MESSAGES = {
    InputProblem.NOT_A_NUMBER: "Enter a number, such as 100 or 0.5",
    InputProblem.NOT_POSITIVE: "Must be greater than zero",
}


def _format(value: float, decimals: int = 4) -> str:
    # Adding 0.0 turns a rounded -0.0 into 0.0, so it is not shown as "-0.0000".
    return f"{round(value, decimals) + 0.0:,.{decimals}f}"


class PriceOptionPresenter(PriceOptionOutputBoundary):
    def __init__(self, view_model: ViewModel[PriceOptionState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: PriceOptionOutputData) -> None:
        error = output_data.standard_error
        borrowed_greeks = output_data.greeks_model != output_data.model
        self._view_model.update(
            PriceOptionState(
                price=_format(output_data.price),
                standard_error="" if error is None else f"± {_format(error)} standard error",
                # Scaled from raw derivatives to the units traders quote.
                greeks=(
                    GreekState(
                        "Delta", _format(output_data.delta), "Price change per 1.00 of spot"
                    ),
                    GreekState(
                        "Gamma", _format(output_data.gamma, 6), "Delta change per 1.00 of spot"
                    ),
                    GreekState(
                        "Vega", _format(output_data.vega / 100), "Price change per 1% volatility"
                    ),
                    GreekState("Theta", _format(output_data.theta / 365), "Price change per day"),
                    GreekState("Rho", _format(output_data.rho / 100), "Price change per 1% rate"),
                ),
                greeks_note=(
                    f"{output_data.model} does not calculate Greeks. "
                    f"These are from {output_data.greeks_model}."
                    if borrowed_greeks
                    else ""
                ),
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
