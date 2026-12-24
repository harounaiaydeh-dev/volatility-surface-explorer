"""How controllers call the price option use case."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.price_option.input_data import PriceOptionInputData


class PriceOptionInputBoundary(ABC):
    @abstractmethod
    def execute(self, input_data: PriceOptionInputData) -> None:
        """Price the option and report the outcome to the output boundary."""
