"""Interfaces for pricing models."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from vol_surface.domain.greeks import Greeks
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract


@dataclass(frozen=True, slots=True)
class PriceEstimate:
    """A model price. `standard_error` is None when the price is exact, not simulated."""

    value: float
    standard_error: float | None = None


class PricingModel(ABC):
    @abstractmethod
    def price(
        self, contract: OptionContract, market: MarketInputs, volatility: float
    ) -> PriceEstimate:
        """Price the option.

        Raises ValueError unless `volatility` is positive and finite, or if it is higher
        than the model can handle.
        """


class GreeksCalculator(ABC):
    """Separate from `PricingModel` so a model without Greeks need not fake them."""

    @abstractmethod
    def greeks(self, contract: OptionContract, market: MarketInputs, volatility: float) -> Greeks:
        """Compute the Greeks. Raises ValueError unless `volatility` is positive and finite."""
