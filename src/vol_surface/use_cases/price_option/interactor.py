"""Prices one option with the chosen model."""

import math
from collections.abc import Mapping
from dataclasses import replace

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PricingModel
from vol_surface.use_cases.price_option.input_boundary import PriceOptionInputBoundary
from vol_surface.use_cases.price_option.input_data import PriceOptionInputData
from vol_surface.use_cases.price_option.output_boundary import PriceOptionOutputBoundary
from vol_surface.use_cases.price_option.output_data import (
    InputProblem,
    PriceOptionOutputData,
    ValuePoint,
)

_VALUE_POINTS = 41  # enough for a smooth curve, and few enough to keep up with typing
_LEAST_REACH, _MOST_REACH = 0.1, 0.9  # as a part of the price


def _values(
    model: PricingModel,
    contract: OptionContract,
    market: MarketInputs,
    volatility: float,
    price: float,
) -> tuple[ValuePoint, ...]:
    """What the option is worth at other stock prices, from the lowest to the highest.

    Reaches two standard deviations to each side, where about 19 in 20 prices end up.
    """
    reach = 2 * volatility * math.sqrt(contract.time_to_expiry)
    reach = min(max(reach, _LEAST_REACH), _MOST_REACH)
    low = min(market.spot, contract.strike) * (1 - reach)
    high = max(market.spot, contract.strike) * (1 + reach)
    step = (high - low) / (_VALUE_POINTS - 1)
    # With the strike, because the value at expiry has its corner there.
    spots = {low + step * index for index in range(_VALUE_POINTS)} | {contract.strike}
    values = {
        spot: model.price(contract, replace(market, spot=spot), volatility).value for spot in spots
    }
    values[market.spot] = price  # a simulation would give a slightly different one
    if not all(math.isfinite(value) for value in values.values()):
        return ()
    return tuple(
        ValuePoint(spot, value, contract.payoff(spot)) for spot, value in sorted(values.items())
    )


class PriceOptionInteractor(PriceOptionInputBoundary):
    """Models are looked up by name, so adding one needs no change here.

    Each model needs Greeks of its own. Another model's can be far off, such as the
    European ones for an American put that is close to being exercised.
    """

    def __init__(
        self,
        presenter: PriceOptionOutputBoundary,
        models: Mapping[str, PricingModel],
        greeks_calculators: Mapping[str, GreeksCalculator],
    ) -> None:
        if models.keys() != greeks_calculators.keys():
            raise ValueError("every model needs a Greeks calculator with the same name")
        self._presenter = presenter
        self._models = models
        self._greeks_calculators = greeks_calculators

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
        calculator = self._greeks_calculators[input_data.model]

        try:
            estimate = model.price(contract, market, volatility)
            greeks = calculator.greeks(contract, market, volatility)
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

        try:
            values = _values(model, contract, market, volatility, estimate.value)
        except (ArithmeticError, ValueError):  # the price itself is still good
            values = ()

        self._presenter.present_success(
            PriceOptionOutputData(
                spot=spot,
                price=estimate.value,
                standard_error=estimate.standard_error,
                delta=greeks.delta,
                gamma=greeks.gamma,
                vega=greeks.vega,
                theta=greeks.theta,
                rho=greeks.rho,
                values=values,
            )
        )
