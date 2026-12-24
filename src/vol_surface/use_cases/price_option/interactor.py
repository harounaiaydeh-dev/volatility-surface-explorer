"""Prices one option with the chosen model."""

import math
from collections.abc import Mapping

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PricingModel
from vol_surface.use_cases.price_option.input_boundary import PriceOptionInputBoundary
from vol_surface.use_cases.price_option.input_data import PriceOptionInputData
from vol_surface.use_cases.price_option.output_boundary import PriceOptionOutputBoundary
from vol_surface.use_cases.price_option.output_data import InputProblem, PriceOptionOutputData


class PriceOptionInteractor(PriceOptionInputBoundary):
    """Models are looked up by name, so adding one needs no change here.

    A model with no entry in `greeks_calculators` uses the `default_greeks` entry.
    """

    def __init__(
        self,
        presenter: PriceOptionOutputBoundary,
        models: Mapping[str, PricingModel],
        greeks_calculators: Mapping[str, GreeksCalculator],
        default_greeks: str,
    ) -> None:
        if default_greeks not in greeks_calculators:
            raise ValueError(f"no Greeks calculator named {default_greeks!r}")
        self._presenter = presenter
        self._models = models
        self._greeks_calculators = greeks_calculators
        self._default_greeks = default_greeks

    def execute(self, input_data: PriceOptionInputData) -> None:
        problems: dict[str, InputProblem] = {}

        def check(field: str, value: float | None, *, positive: bool) -> float:
            if value is None or not math.isfinite(value):
                problems[field] = InputProblem.NOT_A_NUMBER
                return math.nan
            if positive and value <= 0:
                problems[field] = InputProblem.NOT_POSITIVE
            return value

        spot = check("spot", input_data.spot, positive=True)
        strike = check("strike", input_data.strike, positive=True)
        time_to_expiry = check("time_to_expiry", input_data.time_to_expiry, positive=True)
        rate = check("rate", input_data.rate, positive=False)
        dividend_yield = check("dividend_yield", input_data.dividend_yield, positive=False)
        volatility = check("volatility", input_data.volatility, positive=True)
        if problems:
            self._presenter.present_invalid_input(problems)
            return

        contract = OptionContract(strike, time_to_expiry, OptionType(input_data.option_type))
        market = MarketInputs(spot, rate, dividend_yield)
        model = self._models[input_data.model]
        greeks_model = (
            input_data.model
            if input_data.model in self._greeks_calculators
            else self._default_greeks
        )

        try:
            estimate = model.price(contract, market, volatility)
            greeks = self._greeks_calculators[greeks_model].greeks(contract, market, volatility)
        except (ArithmeticError, ValueError):  # overflow, or log and division of a rounded zero
            self._presenter.present_calculation_failure()
            return

        results = (
            estimate.value,
            estimate.standard_error or 0.0,
            greeks.delta,
            greeks.gamma,
            greeks.vega,
            greeks.theta,
            greeks.rho,
        )
        if not all(math.isfinite(result) for result in results):
            self._presenter.present_calculation_failure()
            return

        self._presenter.present_success(
            PriceOptionOutputData(
                model=input_data.model,
                price=estimate.value,
                standard_error=estimate.standard_error,
                greeks_model=greeks_model,
                delta=greeks.delta,
                gamma=greeks.gamma,
                vega=greeks.vega,
                theta=greeks.theta,
                rho=greeks.rho,
            )
        )
