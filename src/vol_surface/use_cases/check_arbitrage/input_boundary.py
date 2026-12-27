"""How controllers call the check arbitrage use case."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.check_arbitrage.input_data import CheckArbitrageInputData


class CheckArbitrageInputBoundary(ABC):
    @abstractmethod
    def execute(self, input_data: CheckArbitrageInputData) -> None:
        """Check the ticker's options chain and report to the output boundary."""
