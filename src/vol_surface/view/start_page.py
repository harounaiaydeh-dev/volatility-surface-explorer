"""What a screen shows until a ticker is loaded: what it is for, and how to begin."""

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from vol_surface.view.style import MUTED_STYLE
from vol_surface.view.ticker_bar import TickerBar

Sketch = Callable[[QPainter, QRectF], None]


class StartPage(QWidget):
    def __init__(self, title: str, text: str, sketch: Sketch, bar: TickerBar) -> None:
        super().__init__()
        # The last two words stay together, or the last could end up alone on a line.
        self.title = QLabel("\N{NO-BREAK SPACE}".join(title.rsplit(" ", 1)))
        self.title.setObjectName("startTitle")
        self.text = QLabel(text)
        self.text.setObjectName("startText")
        hint = QLabel("Type a ticker at the top left, or start with one of these:")
        hint.setStyleSheet(MUTED_STYLE)
        for label in (self.title, self.text, hint):
            label.setWordWrap(True)

        self.examples: list[QPushButton] = []
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for ticker in bar.examples:
            button = QPushButton(ticker)
            self.examples.append(button)
            button.clicked.connect(partial(bar.load, ticker))
            buttons.addWidget(button)
        buttons.addStretch(1)
        hint.setVisible(bool(self.examples))
        bar.started.connect(lambda: self._enable(False))
        bar.finished.connect(lambda: self._enable(True))

        words = QVBoxLayout()
        words.setSpacing(0)
        words.addStretch(2)
        words.addWidget(self.title)
        words.addSpacing(16)
        words.addWidget(self.text)
        words.addSpacing(36)
        words.addWidget(hint)
        words.addSpacing(12)
        words.addLayout(buttons)
        words.addStretch(3)  # a little above the middle
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(56)
        layout.addLayout(words, 4)
        layout.addWidget(_Drawing(sketch), 6)

    def _enable(self, enabled: bool) -> None:
        for button in self.examples:
            button.setEnabled(enabled)


class _Drawing(QWidget):
    def __init__(self, sketch: Sketch) -> None:
        super().__init__()
        self._sketch = sketch
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, _: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = min(self.width(), 1.4 * self.height(), 720)
        area = QRectF(0, 0, width, width / 1.4)
        area.moveCenter(QRectF(self.rect()).center())
        self._sketch(painter, area)
        painter.end()
