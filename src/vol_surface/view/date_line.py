"""Expiry dates along a line in time, to choose one from."""

import math
from collections.abc import Sequence

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFocusEvent, QFont, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from vol_surface.view.style import ACCENT, CHOSEN, MUTED, TEXT

_START, _END = 22, 44  # pixels at the sides, for half of "Today" and half of a date
_DOTS, _LABELS = 12, 24  # pixels from the top
_GAP = 14  # between two labels
_SOON = 0.5  # years. Until then the year goes without saying
_STEPS = {
    Qt.Key.Key_Left: -1,
    Qt.Key.Key_Down: -1,
    Qt.Key.Key_Right: 1,
    Qt.Key.Key_Up: 1,
}


def labels_that_fit(spans: Sequence[tuple[float, float]], order: Sequence[int]) -> set[int]:
    """Which labels to write, so that none overlap. The first in `order` come first.

    Each span is where a label would begin and end.
    """
    written: set[int] = set()
    for index in order:
        begin, end = spans[index]
        if all(
            end + _GAP <= spans[other][0] or begin - _GAP >= spans[other][1] for other in written
        ):
            written.add(index)
    return written


class DateLine(QWidget):
    """Click a date, or use the arrow keys.

    Distances follow the square root of time, or the nearest dates would be on top of each
    other. Expected price moves grow the same way.
    """

    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.index = -1  # of the chosen date, or -1 if there are none
        self._labels: list[str] = []
        self._years: list[float] = []
        self._hovered = -1
        self._ring = False
        self.setFixedHeight(46)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Expiry date")

    @property
    def label(self) -> str:
        return self._labels[self.index] if self._labels else ""

    def show_dates(
        self, labels: Sequence[str], years: Sequence[float], sizes: Sequence[int]
    ) -> None:
        """Keep the chosen date if it is still there. Otherwise choose the largest one.

        Always reports a change, because the data behind the dates is new.
        """
        chosen = self.label
        self._labels, self._years = list(labels), list(years)
        self._hovered = -1
        if chosen in labels:
            self.index = self._labels.index(chosen)
        else:
            self.index = sizes.index(max(sizes)) if labels else -1
        self._report()

    def choose(self, index: int) -> None:
        if index != self.index and 0 <= index < len(self._labels):
            self.index = index
            self._report()

    def _report(self) -> None:
        self.setAccessibleDescription(self.label)
        self.update()
        self.changed.emit()

    def place(self, years: float) -> float:
        """How far along the line a time is, in pixels."""
        last = self._years[-1] if self._years else 1.0
        return _START + (self.width() - _START - _END) * math.sqrt(years / last)

    def nearest(self, x: float) -> int:
        return min(
            range(len(self._years)),
            key=lambda index: abs(self.place(self._years[index]) - x),
            default=-1,
        )

    def paintEvent(self, _: QPaintEvent) -> None:
        if not self._labels:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        places = [self.place(years) for years in self._years]
        self._draw_dots(painter, places)

        texts = [
            label
            if years >= _SOON or index == self.index
            else label.rpartition(" ")[0]  # without the year
            for index, (label, years) in enumerate(zip(self._labels, self._years, strict=True))
        ]
        # "Today" comes last in the lists, and before all of the dates on the line.
        texts.append("Today")
        places.append(_START)
        painter.setFont(self._font(chosen=True))  # the widest it gets
        widths = [painter.fontMetrics().horizontalAdvance(text) for text in texts]
        spans = [
            (place - width / 2, place + width / 2)
            for place, width in zip(places, widths, strict=True)
        ]
        ends = [self.index, *([self._hovered] if self._hovered >= 0 else []), len(places) - 1]
        order = dict.fromkeys([*ends, len(self._labels) - 1, *range(len(self._labels))])
        for index in labels_that_fit(spans, list(order)):
            chosen = index == self.index
            painter.setFont(self._font(chosen))
            painter.setPen(QColor(CHOSEN if chosen else TEXT if index == self._hovered else MUTED))
            begin, end = spans[index]
            painter.drawText(
                QRectF(begin - 2, _LABELS, end - begin + 4, self.height() - _LABELS),
                Qt.AlignmentFlag.AlignCenter,
                texts[index],
            )

    def _draw_dots(self, painter: QPainter, places: Sequence[float]) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        for index, place in enumerate(places):
            chosen, hovered = index == self.index, index == self._hovered
            painter.setBrush(QColor(CHOSEN if chosen else TEXT if hovered else MUTED))
            radius = 6 if chosen else 5 if hovered else 3
            painter.drawEllipse(QPointF(place, _DOTS), radius, radius)
        if self._ring:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QColor(ACCENT))
            painter.drawEllipse(QPointF(places[self.index], _DOTS), 10, 10)

    def _font(self, chosen: bool) -> QFont:
        font = QFont(self.font())
        font.setWeight(QFont.Weight.Bold if chosen else QFont.Weight.Normal)
        return font

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self.hover(self.nearest(event.position().x()))

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self.hover(-1)

    def hover(self, index: int) -> None:
        """Make a date stand out as the one that a click would choose. -1 is none."""
        if index != self._hovered:
            self._hovered = index
            self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.choose(self.nearest(event.position().x()))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        step = _STEPS.get(Qt.Key(event.key()))
        if step is None:
            super().keyPressEvent(event)
        else:
            self.choose(self.index + step)

    def focusInEvent(self, event: QFocusEvent) -> None:
        self._ring = event.reason() != Qt.FocusReason.MouseFocusReason  # a click needs none
        super().focusInEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self._ring = False
        super().focusOutEvent(event)
