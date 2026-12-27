"""The navigation down the left side of the window."""

from PySide6.QtCore import QByteArray, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QButtonGroup, QFrame, QLabel, QPushButton, QVBoxLayout

from vol_surface.view.style import ACCENT, ICONS, MUTED

_ICON_SIZE = 18


class Sidebar(QFrame):
    """One button per screen, with exactly one of them selected."""

    selected = Signal(int)  # the position of the button, counting from 0

    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(210)
        self._group = QButtonGroup(self)
        self._group.idToggled.connect(self._toggled)

        heading = QLabel(title)
        heading.setObjectName("appTitle")
        heading.setWordWrap(True)
        self._buttons = QVBoxLayout()
        self._buttons.setSpacing(4)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 20, 12, 20)
        layout.setSpacing(20)
        layout.addWidget(heading)
        layout.addLayout(self._buttons)
        layout.addStretch()

    def add(self, text: str, icon: str) -> QPushButton:
        """Add a button. The first one added starts out selected."""
        position = len(self._group.buttons())
        button = QPushButton(_icon(icon), text)
        button.setObjectName("navigation")
        button.setCheckable(True)
        button.setIconSize(QSize(_ICON_SIZE, _ICON_SIZE))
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


def _icon(name: str) -> QIcon:
    """The icon in grey, and in the accent colour for when its button is selected."""
    drawing = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    icon = QIcon()
    for color, state in ((MUTED, QIcon.State.Off), (ACCENT, QIcon.State.On)):
        renderer = QSvgRenderer(QByteArray(drawing.replace("currentColor", color).encode()))
        pixmap = QPixmap(_ICON_SIZE * 3, _ICON_SIZE * 3)  # sharp on high-resolution screens
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        icon.addPixmap(pixmap, QIcon.Mode.Normal, state)
    return icon
