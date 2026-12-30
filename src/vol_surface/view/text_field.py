"""A labelled text box with room for an error message below it."""

from PySide6.QtWidgets import QLabel, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from vol_surface.view.style import ERROR_STYLE


class TextField(QWidget):
    def __init__(self, label: str, value: str) -> None:
        super().__init__()
        self.input = QLineEdit(value)
        heading = QLabel(label)
        heading.setBuddy(self.input)
        self.error = QLabel()
        self.error.setStyleSheet(f"{ERROR_STYLE} font-size: 14px;")
        # Always there, and no wider than the box, so that a message moves nothing.
        self.error.setFixedHeight(18)
        self.error.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        for widget in (heading, self.input, self.error):
            layout.addWidget(widget)

    def show_error(self, message: str) -> None:
        """Mark the field and explain why, or clear the mark if there is no message."""
        self.error.setText(message)
        self.input.setProperty("invalid", bool(message))
        self.input.style().polish(self.input)  # stylesheets do not notice property changes
