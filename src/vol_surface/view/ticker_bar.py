"""A ticker box and button that run a task in the background."""

from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from vol_surface.view.loading_bar import LoadingBar
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.style import MUTED_STYLE
from vol_surface.view.worker import Worker


class TickerBar(QWidget):
    """Calls `task` with the ticker on a worker thread, one run at a time.

    A ticker loaded on one screen is loaded by the others too, once they are shown.
    """

    started = Signal()
    failed = Signal()  # the task raised an unexpected error

    def __init__(self, task: Callable[[str], None], shared: SharedTicker) -> None:
        super().__init__()
        self._task = task
        self._shared = shared
        self._handled = 0  # the shared ticker's request count at the last run
        self._worker = Worker(self)
        self._worker.succeeded.connect(self._finish)
        self._worker.failed.connect(self._fail)

        self.ticker = QLineEdit(shared.text)
        self.ticker.setPlaceholderText("Ticker, such as AAPL")
        self.ticker.setFixedWidth(260)
        self.ticker.returnPressed.connect(self._submit)
        self.button = QPushButton("Load")
        self.button.clicked.connect(self._submit)
        self.progress = QLabel("Loading. Tickers with many expiries can take a while.")
        self.progress.setStyleSheet(MUTED_STYLE)
        self.progress.setVisible(False)
        self.loading = LoadingBar()

        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self.ticker)
        row.addWidget(self.button)
        row.addWidget(self.progress)
        row.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addLayout(row)
        layout.addWidget(self.loading)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._catch_up()

    def _catch_up(self) -> None:
        """Load the shared ticker if another screen has asked for it since our last run."""
        idle = self.button.isEnabled()
        if idle and self.isVisible() and self._handled != self._shared.requests:
            self.ticker.setText(self._shared.text)
            self._run()

    def _submit(self) -> None:
        if self.button.isEnabled():  # Enter still works during a run
            self._shared.request(self.ticker.text())
            self._run()

    def _run(self) -> None:
        self._handled = self._shared.requests
        self._set_busy(True)
        self.started.emit()
        ticker = self._shared.text
        self._worker.start(lambda: self._task(ticker))

    def _set_busy(self, busy: bool) -> None:
        self.button.setEnabled(not busy)
        self.progress.setVisible(busy)
        if busy:
            self.loading.start()
        else:
            self.loading.stop()

    def _finish(self) -> None:
        self._set_busy(False)
        self._catch_up()  # another screen may have asked for a new ticker meanwhile

    def _fail(self) -> None:
        self.failed.emit()
        self._finish()
