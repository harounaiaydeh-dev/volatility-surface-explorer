"""The names of the screens, along the top of the window."""

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QWidget

from vol_surface.view.style import ACCENT

_DOT = 3  # pixels, its radius


class Navigation(QWidget):
    """One button per screen, with exactly one of them selected."""

    selected = Signal(int)  # the position of the button, counting from 0

    def __init__(self) -> None:
        super().__init__()
        self._group = QButtonGroup(self)
        self._group.idToggled.connect(self._toggled)
        self._buttons = QHBoxLayout(self)
        self._buttons.setContentsMargins(0, 0, 0, 0)
        self._buttons.setSpacing(4)

    def add(self, text: str) -> QPushButton:
        """Add a button. The first one added starts out selected."""
        position = len(self._group.buttons())
        button = _ScreenButton(text)
        button.setObjectName("navigation")
        button.setCheckable(True)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # a click needs no focus ring
        button.setShortcut(f"Ctrl+{position + 1}")  # Qt turns Ctrl into Command on a Mac
        button.setToolTip(button.shortcut().toString(button.shortcut().SequenceFormat.NativeText))
        self._group.addButton(button, position)
        self._buttons.addWidget(button)
        if position == 0:
            button.setChecked(True)
        return button

    def _toggled(self, position: int, checked: bool) -> None:
        if checked:
            self.selected.emit(position)


class _ScreenButton(QPushButton):
    """Has a dot below its text while it is selected, so that colour is not the only sign."""

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self.isChecked():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(ACCENT))
        painter.drawEllipse(QPointF(self.width() / 2, self.height() - _DOT - 1), _DOT, _DOT)
        painter.end()
