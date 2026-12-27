"""The options chain screen: a ticker box above the table of quotes that passed the filters."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.state import COLUMNS, LoadChainState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.text_table import TextTable
from vol_surface.view.ticker_bar import TickerBar

NUMBER_COLUMNS = {"Strike", "Bid", "Ask", "Volume", "Open interest"}


class ChainView(QWidget):
    # The view model is updated on the worker's thread. Passing its state through
    # a signal moves it to the UI thread, the only one allowed to touch widgets.
    _state_changed = Signal(object)

    def __init__(
        self,
        controller: LoadChainController,
        view_model: ViewModel[LoadChainState],
        ticker: SharedTicker,
    ) -> None:
        super().__init__()
        self.bar = TickerBar(controller.load, ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.header = ResultHeader("Enter a ticker to see its options.")
        self.bar.started.connect(self.header.hide_hint)

        self.table = TextTable(COLUMNS, numbers=NUMBER_COLUMNS)

        layout = QVBoxLayout(self)
        layout.addWidget(self.bar)
        layout.addWidget(self.header)
        layout.addWidget(self.table, 1)
        layout.addStretch(0)  # keeps the rest at the top while the table is hidden

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _show_unexpected_error(self) -> None:
        self._show(LoadChainState(error="Something went wrong while loading. Try again."))

    def _show(self, state: LoadChainState) -> None:
        self.header.show_result(state.error, state.notice, state.facts, state.detail)
        self.table.show_rows(state.rows)
        self.table.setVisible(bool(state.rows))
