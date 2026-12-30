"""A row of buttons for choosing one of a few options."""

from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QWidget


class SegmentedControl(QWidget):
    """Shows every option at once, unlike a drop-down list. The first starts out selected."""

    changed = Signal()

    def __init__(self, options: Sequence[tuple[str, str]]) -> None:
        """Each option is its text and the value it stands for."""
        super().__init__()
        self.buttons: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        for text, value in options:
            button = QPushButton(text)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # a click needs no focus ring
            button.setCheckable(True)
            button.setChecked(not self.buttons)
            group.addButton(button)
            layout.addWidget(button, 1)
            self.buttons[value] = button
        group.buttonToggled.connect(self._toggled)

    @property
    def value(self) -> str:
        return next(value for value, button in self.buttons.items() if button.isChecked())

    def _toggled(self, _: object, checked: bool) -> None:
        if checked:  # the button being switched off reports a change too
            self.changed.emit()
