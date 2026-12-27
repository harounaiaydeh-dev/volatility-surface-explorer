"""Turns the arbitrage form's text into a use case request."""

from vol_surface.use_cases.check_arbitrage.input_boundary import CheckArbitrageInputBoundary
from vol_surface.use_cases.check_arbitrage.input_data import CheckArbitrageInputData


class CheckArbitrageController:
    def __init__(self, interactor: CheckArbitrageInputBoundary) -> None:
        self._interactor = interactor

    def check(self, ticker: str) -> None:
        self._interactor.execute(CheckArbitrageInputData(ticker))
