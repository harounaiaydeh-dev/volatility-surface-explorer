"""How the check arbitrage use case reports its outcome."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.check_arbitrage.output_data import CheckArbitrageOutputData
from vol_surface.use_cases.filtered_chain import LoadProblem


class CheckArbitrageOutputBoundary(ABC):
    """Exactly one of these methods is called for each request."""

    @abstractmethod
    def present_success(self, output_data: CheckArbitrageOutputData) -> None:
        """The checks ran. Finding nothing is a success too."""

    @abstractmethod
    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None: ...
