"""The ticker that every screen is looking at."""

from PySide6.QtCore import QObject


class SharedTicker(QObject):
    """Counts requests, so that each screen can tell whether it has shown the latest one."""

    def __init__(self, text: str = "") -> None:
        super().__init__()
        self.text = text
        self.requests = 1 if text else 0

    def request(self, text: str) -> None:
        self.text = text
        self.requests += 1
