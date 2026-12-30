"""One Greek: its name, value and meaning."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from vol_surface.interface_adapters.price_option.state import GreekState
from vol_surface.view.style import MUTED_STYLE, NO_VALUE


class GreekTile(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumWidth(150)  # fits most values, so the layout does not follow the digits
        self.name = QLabel()
        self.value = QLabel()
        self.value.setStyleSheet("font-size: 22px; font-weight: 600;")
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.meaning = QLabel()
        self.meaning.setStyleSheet(f"{MUTED_STYLE} font-size: 14px;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        for label in (self.name, self.value, self.meaning):
            layout.addWidget(label)

    def show_greek(self, greek: GreekState) -> None:
        self.name.setText(greek.name)
        self.value.setText(greek.value)
        self.meaning.setText(greek.meaning)

    def clear(self) -> None:
        """Keep the name and meaning, but show that there is no value."""
        self.value.setText(NO_VALUE)
