"""The arbitrage screen: a ticker box above a table of prices that contradict each other."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHeaderView, QLabel, QVBoxLayout, QWidget

from vol_surface.interface_adapters.check_arbitrage.controller import CheckArbitrageController
from vol_surface.interface_adapters.check_arbitrage.state import COLUMNS, CheckArbitrageState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.style import ERROR_STYLE, show_text
from vol_surface.view.text_table import TextTable
from vol_surface.view.ticker_bar import TickerBar

SHORT_COLUMNS = ("Expiry", "Profit per share")  # the others hold sentences and need the room


class ArbitrageView(QWidget):
    # Moves state from the worker's thread to the UI thread, as in ChainView.
    _state_changed = Signal(object)

    def __init__(
        self,
        controller: CheckArbitrageController,
        view_model: ViewModel[CheckArbitrageState],
        starting_ticker: str = "",
    ) -> None:
        super().__init__()
        self.bar = TickerBar(controller.check, "Check for arbitrage", starting_ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.error = QLabel()
        self.error.setStyleSheet(ERROR_STYLE)
        self.notice = QLabel()
        self.notice.setStyleSheet("font-weight: 600;")
        self.summary = QLabel()
        self.result = QLabel()
        self.table = TextTable(COLUMNS, numbers={"Profit per share"})
        for name in SHORT_COLUMNS:
            self.table.horizontalHeader().setSectionResizeMode(
                COLUMNS.index(name), QHeaderView.ResizeMode.ResizeToContents
            )

        layout = QVBoxLayout(self)
        layout.addWidget(self.bar)
        for label in (self.error, self.notice, self.summary, self.result):
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addWidget(self.table, 1)

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _show_unexpected_error(self) -> None:
        self._show(CheckArbitrageState(error="Something went wrong while checking. Try again."))

    def _show(self, state: CheckArbitrageState) -> None:
        show_text(self.error, state.error)
        show_text(self.notice, state.notice)
        show_text(self.summary, state.summary)
        show_text(self.result, state.result)
        self.table.show_rows(state.rows)
