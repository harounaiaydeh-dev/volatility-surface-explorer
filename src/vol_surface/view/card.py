"""A titled panel that groups related things on a screen."""

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


class Card(QFrame):
    """Add contents to `body`, below the title."""

    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("card")  # the stylesheet finds it by this name
        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 16, 20, 20)
        self.body.setSpacing(12)
        self.body.addWidget(heading)
