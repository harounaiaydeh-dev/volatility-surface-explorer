"""The options chain screen: a ticker box above the table of quotes that passed the filters."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.state import COLUMNS, LoadChainState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.style import ERROR_STYLE, show_text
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
        starting_ticker: str = "",
    ) -> None:
        super().__init__()
        self.bar = TickerBar(controller.load, "Load chain", starting_ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.error = QLabel()
        self.error.setStyleSheet(ERROR_STYLE)
        self.notice = QLabel()
        self.notice.setStyleSheet("font-weight: 600;")
        self.summary = QLabel()
        self.removed = QLabel()

        self.table = TextTable(COLUMNS, numbers=NUMBER_COLUMNS)

        layout = QVBoxLayout(self)
        layout.addWidget(self.bar)
        for label in (self.error, self.notice, self.summary, self.removed):
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addWidget(self.table, 1)

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _show_unexpected_error(self) -> None:
        self._show(LoadChainState(error="Something went wrong while loading. Try again."))

    def _show(self, state: LoadChainState) -> None:
        show_text(self.error, state.error)
        show_text(self.notice, state.notice)
        show_text(self.summary, state.summary)
        show_text(self.removed, state.removed)
        self.table.show_rows(state.rows)
