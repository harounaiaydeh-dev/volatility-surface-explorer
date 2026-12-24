"""Runs slow work off the UI thread."""

import contextlib
import logging
from collections.abc import Callable
from threading import Thread

from PySide6.QtCore import QObject, Signal

_logger = logging.getLogger(__name__)


class Worker(QObject):
    """Emits exactly one of its signals after each task.

    Qt delivers signals on the thread of the object that receives them, so slots
    on widgets run safely on the UI thread. The task itself must not touch widgets.
    """

    succeeded = Signal()
    failed = Signal()

    def start(self, task: Callable[[], None]) -> None:
        # A daemon thread, so closing the window does not wait for a slow download.
        Thread(target=self._run, args=(task,), daemon=True).start()

    def _run(self, task: Callable[[], None]) -> None:
        outcome = self.succeeded
        try:
            task()
        except Exception:
            _logger.exception("Background task failed")
            outcome = self.failed
        # Raised if the window was closed while the task was running.
        with contextlib.suppress(RuntimeError):
            outcome.emit()
