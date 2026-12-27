"""The arbitrage screen: a ticker box above a table of prices that contradict each other."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHeaderView, QVBoxLayout, QWidget

from vol_surface.interface_adapters.check_arbitrage.controller import CheckArbitrageController
from vol_surface.interface_adapters.check_arbitrage.state import COLUMNS, CheckArbitrageState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.text_table import TextTable
from vol_surface.view.ticker_bar import TickerBar

FITTED_COLUMNS = ("Expiry", "Details", "Profit per share")  # the other one gets what is left


class ArbitrageView(QWidget):
    # Moves state from the worker's thread to the UI thread, as in ChainView.
    _state_changed = Signal(object)

    def __init__(
        self,
        controller: CheckArbitrageController,
        view_model: ViewModel[CheckArbitrageState],
        ticker: SharedTicker,
    ) -> None:
        super().__init__()
        self.bar = TickerBar(controller.check, ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.header = ResultHeader("Enter a ticker to check its prices for arbitrage.")
        self.bar.started.connect(self.header.hide_hint)
        self.table = TextTable(COLUMNS, numbers={"Profit per share"})
        for name in FITTED_COLUMNS:
            self.table.horizontalHeader().setSectionResizeMode(
                COLUMNS.index(name), QHeaderView.ResizeMode.ResizeToContents
            )

        layout = QVBoxLayout(self)
        layout.addWidget(self.bar)
        layout.addWidget(self.header)
        layout.addWidget(self.table, 1)
        layout.addStretch(0)  # keeps the rest at the top while the table is hidden

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _show_unexpected_error(self) -> None:
        self._show(CheckArbitrageState(error="Something went wrong while checking. Try again."))

    def _show(self, state: CheckArbitrageState) -> None:
        self.header.show_result(state.error, state.notice, state.facts, state.detail)
        self.table.show_rows(state.rows)
        self.table.setVisible(bool(state.rows))
