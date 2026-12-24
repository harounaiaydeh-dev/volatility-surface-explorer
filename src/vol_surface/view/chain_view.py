"""The options chain screen: a ticker box above the table of quotes that passed the filters."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.state import COLUMNS, LoadChainState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.worker import Worker

ERROR_STYLE = "color: #d64545;"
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
        self._controller = controller
        self._worker = Worker(self)
        self._worker.succeeded.connect(self._finish)
        self._worker.failed.connect(self._fail)

        self.ticker = QLineEdit(starting_ticker)
        self.ticker.setPlaceholderText("Ticker, such as AAPL")
        self.ticker.returnPressed.connect(self._submit)
        self.load_button = QPushButton("Load chain")
        self.load_button.clicked.connect(self._submit)

        self.progress = QLabel("Loading. Tickers with many expiries can take a while.")
        self.error = QLabel()
        self.error.setStyleSheet(ERROR_STYLE)
        self.notice = QLabel()
        self.notice.setStyleSheet("font-weight: 600;")
        self.summary = QLabel()
        self.removed = QLabel()
        for label in (self.error, self.notice, self.summary, self.removed):
            label.setWordWrap(True)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)

        form = QHBoxLayout()
        form.addWidget(self.ticker)
        form.addWidget(self.load_button)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        for label in (self.progress, self.error, self.notice, self.summary, self.removed):
            layout.addWidget(label)
        layout.addWidget(self.table, 1)

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)
        self._finish()

    def _submit(self) -> None:
        if not self.load_button.isEnabled():  # Enter was pressed during a load
            return
        self.load_button.setEnabled(False)
        self.progress.setVisible(True)
        ticker = self.ticker.text()
        self._worker.start(lambda: self._controller.load(ticker))

    def _finish(self) -> None:
        self.load_button.setEnabled(True)
        self.progress.setVisible(False)

    def _fail(self) -> None:
        self._show(LoadChainState(error="Something went wrong while loading. Try again."))
        self._finish()

    def _show(self, state: LoadChainState) -> None:
        for label, text in (
            (self.error, state.error),
            (self.notice, state.notice),
            (self.summary, state.summary),
            (self.removed, state.removed),
        ):
            label.setText(text)
            label.setVisible(bool(text))

        self.table.setRowCount(len(state.rows))
        for row, texts in enumerate(state.rows):
            for column, text in enumerate(texts):
                item = QTableWidgetItem(text)
                if COLUMNS[column] not in TEXT_COLUMNS:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.table.setItem(row, column, item)
