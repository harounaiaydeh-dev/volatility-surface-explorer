"""A labelled text box with room for an error message below it."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from vol_surface.view.style import ERROR_STYLE, MUTED_STYLE


class TextField(QWidget):
    def __init__(self, label: str, value: str, unit: str = "") -> None:
        super().__init__()
        self.input = QLineEdit(value)
        heading = QLabel(label)
        heading.setBuddy(self.input)
        heading.setStyleSheet(MUTED_STYLE)
        if unit:
            self._add_unit(unit)
        self.error = QLabel()
        self.error.setStyleSheet(f"{ERROR_STYLE} font-size: 14px;")
        # Always there, and no wider than the box, so that a message moves nothing.
        self.error.setFixedHeight(18)
        self.error.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        for widget in (heading, self.input, self.error):
            layout.addWidget(widget)

    def _add_unit(self, unit: str) -> None:
        """At the right end of the box, where the typed text stops before it."""
        text = QLabel(unit)
        text.setStyleSheet(MUTED_STYLE)
        text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        inside = QHBoxLayout(self.input)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.addWidget(text, 0, Qt.AlignmentFlag.AlignRight)
        self.input.setTextMargins(0, 0, text.sizeHint().width() + 8, 0)

    def show_error(self, message: str) -> None:
        """Mark the field and explain why, or clear the mark if there is no message."""
        self.error.setText(message)
        self.input.setProperty("invalid", bool(message))
        self.input.style().polish(self.input)  # stylesheets do not notice property changes
