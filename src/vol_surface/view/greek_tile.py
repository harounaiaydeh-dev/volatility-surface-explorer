"""One Greek: its name, value and meaning."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from vol_surface.interface_adapters.price_option.state import GreekState
from vol_surface.view.style import ACCENT, MUTED_STYLE, NO_VALUE


class GreekTile(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.name = ""
        self.value = NO_VALUE
        self._line = QLabel()  # a single label, so that both texts stand on the same line
        self._line.setTextFormat(Qt.TextFormat.RichText)
        self._line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._meaning = QLabel()
        self._meaning.setStyleSheet(f"{MUTED_STYLE} font-size: 14px;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addStrut(186)  # as wide as most values, so that the row stays put. Grows if needed
        layout.addWidget(self._line)
        layout.addWidget(self._meaning)

    def show_greek(self, greek: GreekState) -> None:
        self.name = greek.name
        self._meaning.setText(greek.meaning)
        self._show_value(greek.value)

    def clear(self) -> None:
        """Keep the name and meaning, but show that there is no value."""
        self._show_value(NO_VALUE)

    def _show_value(self, value: str) -> None:
        self.value = value
        text = value.replace("-", "\N{MINUS SIGN}")  # as wide as a plus sign
        self._line.setText(
            f'<span style="color: {ACCENT}; font-weight: 600">{self.name}</span>&nbsp; '
            f'<span style="font-size: 24px; font-weight: 700">{text}</span>'
        )
