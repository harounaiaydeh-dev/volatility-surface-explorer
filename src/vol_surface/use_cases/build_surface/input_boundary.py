"""How controllers call the build surface use case."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.build_surface.input_data import BuildSurfaceInputData


class BuildSurfaceInputBoundary(ABC):
    @abstractmethod
    def execute(self, input_data: BuildSurfaceInputData) -> None:
        """Build the ticker's volatility surface and report to the output boundary."""
