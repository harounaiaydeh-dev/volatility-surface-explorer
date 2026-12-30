"""A ticker box and button that run a task in the background."""

from collections.abc import Callable, Sequence

from PySide6.QtCore import Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QWidget

from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.worker import Worker


class TickerBar(QWidget):
    """Calls `task` with the ticker on a worker thread, one run at a time.

    A ticker loaded on one screen is loaded by the others too, once they are shown.
    """

    started = Signal()
    finished = Signal()  # with or without an error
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
        self.ticker.setObjectName("ticker")  # the stylesheet finds it by this name
        self.ticker.setPlaceholderText("Ticker")
        self.ticker.setFixedWidth(130)
        self.ticker.returnPressed.connect(self._submit)
        self.button = QPushButton("Load")
        self.button.setObjectName("main")
        self.button.clicked.connect(self._submit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self.ticker)
        layout.addWidget(self.button)
        layout.addStretch()

    @property
    def examples(self) -> Sequence[str]:
        return self._shared.examples

    def load(self, ticker: str) -> None:
        """Load it as if it had been typed."""
        self.ticker.setText(ticker)
        self._submit()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._catch_up()
        if not self._shared.requests:  # nothing to look at yet, so typing comes first
            self.ticker.setFocus()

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
        self.button.setEnabled(False)
        self.started.emit()
        ticker = self._shared.text
        self._worker.start(lambda: self._task(ticker))

    def _finish(self) -> None:
        self.button.setEnabled(True)
        self.finished.emit()
        self._catch_up()  # another screen may have asked for a new ticker meanwhile

    def _fail(self) -> None:
        self.failed.emit()
        self._finish()
