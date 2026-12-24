"""How the price option use case reports its outcome."""

from abc import ABC, abstractmethod
from collections.abc import Mapping

from vol_surface.use_cases.price_option.output_data import InputProblem, PriceOptionOutputData


class PriceOptionOutputBoundary(ABC):
    """Exactly one of these methods is called for each request."""

    @abstractmethod
    def present_success(self, output_data: PriceOptionOutputData) -> None: ...

    @abstractmethod
    def present_invalid_input(self, problems: Mapping[str, InputProblem]) -> None:
        """Keys are the field names of `PriceOptionInputData`."""

    @abstractmethod
    def present_calculation_failure(self) -> None:
        """The inputs are valid but too extreme for the model to give a finite answer."""
