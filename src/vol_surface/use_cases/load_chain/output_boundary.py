"""How the load chain use case reports its outcome."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.filtered_chain import LoadProblem
from vol_surface.use_cases.load_chain.output_data import LoadChainOutputData


class LoadChainOutputBoundary(ABC):
    """Exactly one of these methods is called for each request."""

    @abstractmethod
    def present_success(self, output_data: LoadChainOutputData) -> None: ...

    @abstractmethod
    def present_failure(self, ticker: str, problem: LoadProblem) -> None: ...
