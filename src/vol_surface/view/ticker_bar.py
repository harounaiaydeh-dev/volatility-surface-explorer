"""A ticker box and button that run a task in the background."""

from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from vol_surface.view.worker import Worker


class TickerBar(QWidget):
    """Calls `task` with the typed ticker on a worker thread, one run at a time."""

    failed = Signal()  # the task raised an unexpected error

    def __init__(
        self, task: Callable[[str], None], button_text: str, starting_ticker: str = ""
    ) -> None:
        super().__init__()
        self._task = task
        self._worker = Worker(self)
        self._worker.succeeded.connect(self._finish)
        self._worker.failed.connect(self._fail)

        self.ticker = QLineEdit(starting_ticker)
        self.ticker.setPlaceholderText("Ticker, such as AAPL")
        self.ticker.returnPressed.connect(self._submit)
        self.button = QPushButton(button_text)
        self.button.clicked.connect(self._submit)
        self.progress = QLabel("Loading. Tickers with many expiries can take a while.")
        self.progress.setVisible(False)

        row = QHBoxLayout()
        row.addWidget(self.ticker)
        row.addWidget(self.button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row)
        layout.addWidget(self.progress)

    def _submit(self) -> None:
        if not self.button.isEnabled():  # Enter was pressed during a run
            return
        self.button.setEnabled(False)
        self.progress.setVisible(True)
        ticker = self.ticker.text()
        self._worker.start(lambda: self._task(ticker))

    def _finish(self) -> None:
        self.button.setEnabled(True)
        self.progress.setVisible(False)

    def _fail(self) -> None:
        self.failed.emit()
        self._finish()
