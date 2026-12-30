"""The ticker that every screen is looking at."""

from collections.abc import Sequence

from PySide6.QtCore import QObject


class SharedTicker(QObject):
    """Counts requests, so that each screen can tell whether it has shown the latest one."""

    def __init__(self, text: str = "", examples: Sequence[str] = ()) -> None:
        """`examples` are tickers to offer to someone who has none in mind."""
        super().__init__()
        self.text = text
        self.examples = examples
        self.requests = 1 if text else 0

    def request(self, text: str) -> None:
        self.text = text
        self.requests += 1
