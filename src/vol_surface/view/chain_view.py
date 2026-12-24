"""The options chain screen: a ticker box above the table of quotes that passed the filters."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.state import COLUMNS, LoadChainState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.style import ERROR_STYLE, show_text
from vol_surface.view.ticker_bar import TickerBar

TEXT_COLUMNS = {"Expiry", "Type"}  # the rest are numbers, aligned right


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

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)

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

        self.table.setRowCount(len(state.rows))
        for row, texts in enumerate(state.rows):
            for column, text in enumerate(texts):
                item = QTableWidgetItem(text)
                if COLUMNS[column] not in TEXT_COLUMNS:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.table.setItem(row, column, item)
