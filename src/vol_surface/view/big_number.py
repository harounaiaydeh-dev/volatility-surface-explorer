"""A number in the largest type that fits."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontMetrics, QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy

_SIZES = (92, 76, 60, 48, 36, 28)  # pixels


class BigNumber(QLabel):
    def __init__(self) -> None:
        super().__init__()
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        # As tall as the largest size, and no wider than the space there is.
        self.setFixedHeight(_SIZES[0] + 8)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def show_number(self, text: str) -> None:
        self.setText(text)
        self._fit()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        font = QFont(self.font())
        font.setWeight(QFont.Weight.Bold)
        size = _SIZES[-1]
        for candidate in _SIZES:
            font.setPixelSize(candidate)
            if QFontMetrics(font).horizontalAdvance(self.text()) <= self.width():
                size = candidate
                break
        style = f"font-size: {size}px; font-weight: 700;"
        if style != self.styleSheet():
            self.setStyleSheet(style)
