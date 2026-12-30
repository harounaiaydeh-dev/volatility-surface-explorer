"""What a screen needs for the explain panel to work beside it."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from vol_surface.interface_adapters.explain_screen.state import ScreenContext


class ExplainableScreen(QWidget):
    """Not an abstract class, because Qt's classes cannot be combined with those."""

    context_changed = Signal()  # there is something else to explain

    def context(self) -> ScreenContext:
        """What the screen shows now."""
        raise NotImplementedError
