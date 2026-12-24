"""Turns the options chain form's text into a use case request."""

from vol_surface.use_cases.load_chain.input_boundary import LoadChainInputBoundary
from vol_surface.use_cases.load_chain.input_data import LoadChainInputData


class LoadChainController:
    def __init__(self, interactor: LoadChainInputBoundary) -> None:
        self._interactor = interactor

    def load(self, ticker: str) -> None:
        self._interactor.execute(LoadChainInputData(ticker))
