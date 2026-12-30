"""A thin bar that moves while something is loading."""

from PySide6.QtCore import QRectF, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from vol_surface.view.style import ACCENT, RAISED

_LENGTH = 0.3  # of the full width


class LoadingBar(QWidget):
    """Takes up its space even when idle, so that nothing moves when loading starts."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(3)
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(-_LENGTH)
        self._animation.setEndValue(1.0)
        self._animation.setDuration(1200)
        self._animation.setLoopCount(-1)  # until stopped
        self._animation.valueChanged.connect(self.update)

    @property
    def running(self) -> bool:
        return self._animation.state() is QVariantAnimation.State.Running

    def start(self) -> None:
        self._animation.start()

    def stop(self) -> None:
        self._animation.stop()
        self.update()

    def paintEvent(self, _: QPaintEvent) -> None:
        if not self.running:
            return
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(RAISED))
        left = self._animation.currentValue() * self.width()
        painter.fillRect(QRectF(left, 0, _LENGTH * self.width(), self.height()), QColor(ACCENT))
        painter.end()
