"""A title with the things that belong to it below."""

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class Card(QWidget):
    """Add contents to `body`, below the title."""

    def __init__(self, title: str) -> None:
        super().__init__()
        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(12)
        self.body.addWidget(heading)
