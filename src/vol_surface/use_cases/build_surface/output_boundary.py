"""How the build surface use case reports its outcome."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.build_surface.output_data import BuildSurfaceOutputData, QuoteUsage
from vol_surface.use_cases.filtered_chain import LoadProblem


class BuildSurfaceOutputBoundary(ABC):
    """Exactly one of these methods is called for each request."""

    @abstractmethod
    def present_success(self, output_data: BuildSurfaceOutputData) -> None: ...

    @abstractmethod
    def present_load_failure(self, ticker: str, problem: LoadProblem) -> None: ...

    @abstractmethod
    def present_too_little_data(self, ticker: str, usage: QuoteUsage) -> None:
        """The chain loaded, but has too few good quotes or expiries for a surface."""
