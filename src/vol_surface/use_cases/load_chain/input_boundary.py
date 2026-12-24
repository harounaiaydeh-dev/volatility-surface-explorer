"""How controllers call the load chain use case."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.load_chain.input_data import LoadChainInputData


class LoadChainInputBoundary(ABC):
    @abstractmethod
    def execute(self, input_data: LoadChainInputData) -> None:
        """Load and filter the chain, and report the outcome to the output boundary."""
