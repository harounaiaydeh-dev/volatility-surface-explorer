"""A small label that follows the mouse over a chart and says what is there."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QLabel, QWidget

from vol_surface.view.style import MUTED

_GAP = 14  # pixels from the point it describes


class Readout(QLabel):
    def __init__(self, chart: QWidget) -> None:
        super().__init__(chart)
        self._chart = chart
        self.setObjectName("readout")
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def show_at(self, point: QPoint, value: str, *details: str, clear: int = 0) -> None:
        """Up and to the right of the point, or wherever else on the chart there is room.

        Stays `clear` more pixels to the side, for a mark that is wider than a point.
        """
        lines = "".join(f'<br><span style="color: {MUTED}">{line}</span>' for line in details)
        self.setText(f"<b>{value}</b>{lines}")
        self.adjustSize()
        gap = _GAP + clear
        x = point.x() + gap
        if x + self.width() > self._chart.width():
            x = point.x() - gap - self.width()
        y = min(point.y() - _GAP - self.height(), self._chart.height() - self.height())
        self.move(max(x, 0), max(y, 0))
        self.show()
