"""Turns the surface form's text into a use case request."""

from vol_surface.use_cases.build_surface.input_boundary import BuildSurfaceInputBoundary
from vol_surface.use_cases.build_surface.input_data import BuildSurfaceInputData


class BuildSurfaceController:
    def __init__(self, interactor: BuildSurfaceInputBoundary) -> None:
        self._interactor = interactor

    def build(self, ticker: str) -> None:
        self._interactor.execute(BuildSurfaceInputData(ticker))
