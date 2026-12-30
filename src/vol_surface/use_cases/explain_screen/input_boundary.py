"""Interface of the explain screen use case, called by the controller."""

from abc import ABC, abstractmethod

from vol_surface.use_cases.explain_screen.input_data import ExplainScreenInputData


class ExplainScreenInputBoundary(ABC):
    @abstractmethod
    def execute(self, input_data: ExplainScreenInputData) -> None: ...

    @abstractmethod
    def stop(self) -> None:
        """End the current answer early. May be called from another thread."""
