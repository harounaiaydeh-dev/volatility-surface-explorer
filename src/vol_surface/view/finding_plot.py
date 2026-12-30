"""A chart that shows why an arbitrage finding is a problem."""

from collections.abc import Sequence
from itertools import pairwise

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from vol_surface.interface_adapters.check_arbitrage.state import (
    FindingChart,
    MarkState,
    PointState,
)
from vol_surface.view.axis import round_numbers
from vol_surface.view.readout import Readout
from vol_surface.view.style import BACKGROUND, BUY, LINE, MUTED, SELL, TEXT

_SIDE = 28  # pixels left and right, for half of a number
_ROOM = 36  # above and below the line, for a text
_AXIS = 52  # at the bottom, for the numbers and their name
_WRONG, _COMPARED, _POINT, _RING = 9, 7, 4, 5  # radius of each kind of dot
_BESIDE = 18  # from the middle of a dot to its text
_ROW = 22  # height of a line of text
_CENTER = Qt.AlignmentFlag.AlignCenter


def best_box(
    point: QPointF, size: tuple[float, float], inside: QRectF, avoid: Sequence[QPointF | QRectF]
) -> QRectF:
    """Where to write a text of this size around the point: inside, and over as little of
    what is to be avoided as possible."""
    width, height = size
    right, left = point.x() + _BESIDE, point.x() - _BESIDE - width
    middle = point.y() - height / 2
    up, down = middle - height / 2 - 6, middle + height / 2 + 6
    above, below = point.y() - _BESIDE - height, point.y() + _BESIDE
    places = [(right, middle), (left, middle), (right, up), (left, down), (left, up), (right, down)]
    places += [(point.x() - width / 2, above), (point.x() - width / 2, below)]

    def trouble(box: QRectF) -> int:
        covered = sum(
            1 if isinstance(thing, QPointF) and box.contains(thing) else 100
            for thing in avoid
            if (box.contains(thing) if isinstance(thing, QPointF) else box.intersects(thing))
        )
        return covered + (0 if inside.contains(box) else 1000)

    return min((QRectF(x, y, width, height) for x, y in places), key=trouble)


class FindingPlot(QWidget):
    """The values along a line, with the wrong one off it and joined to where it should be."""

    def __init__(self) -> None:
        super().__init__()
        self._chart: FindingChart | None = None
        self._hovered: PointState | None = None
        self.readout = Readout(self)
        self.setMinimumHeight(220)
        self.setMinimumWidth(380)
        self.setMouseTracking(True)
        self.setAccessibleName("What is wrong with the prices")

    def show_finding(self, chart: FindingChart) -> None:
        self._stop_reading()
        self._chart = chart
        self.setAccessibleDescription(f"{chart.wrong.text}, {chart.wrong_by}")
        self.update()

    def place(self, x: float, y: float) -> QPointF:
        """Where a value is, in pixels."""
        chart = self._chart
        assert chart is not None
        marks: list[PointState | MarkState] = [*chart.points, *chart.compared, chart.wrong]
        left, right = min(mark.x for mark in marks), max(mark.x for mark in marks)
        heights = [chart.limit, *(mark.y for mark in marks)]
        low, high = min(heights), max(heights)
        across = (x - left) / (right - left) if right > left else 0.5
        down = (high - y) / (high - low) if high > low else 0.5
        return QPointF(
            _SIDE + across * (self.width() - 2 * _SIDE),
            _ROOM + down * (self.height() - _AXIS - 2 * _ROOM),
        )

    def boxes(self) -> list[QRectF]:
        """Where the texts go: of the wrong value, and then of those it contradicts."""
        chart = self._chart
        assert chart is not None
        wrong = self.place(chart.wrong.x, chart.wrong.y)
        limit = self.place(chart.wrong.x, chart.limit)
        line = [self.place(point.x, point.y) for point in chart.points]
        compared = [self.place(mark.x, mark.y) for mark in chart.compared]
        avoid: list[QPointF | QRectF] = [*_along(line), *_along([wrong, limit])]
        avoid += [QRectF(dot.x() - 9, dot.y() - 9, 18, 18) for dot in (wrong, limit, *compared)]
        for dot in compared:
            avoid += _along([dot, limit])
        inside = QRectF(0, 0, self.width(), self.height() - _AXIS)

        texts = [(wrong, [chart.wrong.text, chart.wrong_by])]
        texts += [(dot, [mark.text]) for dot, mark in zip(compared, chart.compared, strict=True)]
        placed = []
        for dot, lines in texts:
            width = max(_advance(self._bold(), line) for line in lines) + 2
            box = best_box(dot, (width, _ROW * len(lines)), inside, avoid)
            placed.append(box)
            avoid.append(box)
        return placed

    def paintEvent(self, _: QPaintEvent) -> None:
        chart = self._chart
        if chart is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        line = [self.place(point.x, point.y) for point in chart.points]
        painter.setPen(QPen(QColor(LINE), 2))
        painter.drawPolyline(line)
        for dot in line:
            _draw_dot(painter, dot, _POINT, MUTED)

        wrong = self.place(chart.wrong.x, chart.wrong.y)
        limit = self.place(chart.wrong.x, chart.limit)
        compared = [self.place(mark.x, mark.y) for mark in chart.compared]
        painter.setPen(QPen(QColor(BUY), 2, Qt.PenStyle.DashLine))
        for dot in compared:
            painter.drawLine(dot, limit)
        painter.setPen(QPen(QColor(SELL), 3))
        painter.drawLine(wrong, limit)
        painter.setPen(QPen(QColor(SELL), 2))
        painter.setBrush(QColor(BACKGROUND))
        painter.drawEllipse(limit, _RING, _RING)
        for dot in compared:
            _draw_dot(painter, dot, _COMPARED, BUY)
        _draw_dot(painter, wrong, _WRONG, SELL)
        if self._hovered is not None:
            _draw_dot(painter, self.place(self._hovered.x, self._hovered.y), _RING, TEXT)

        first, *others = boxes = self.boxes()
        for box in boxes:  # in case there was no place away from the line
            painter.fillRect(box.adjusted(0, 4, 0, -4), QColor(BACKGROUND))
        painter.setFont(self._bold())
        painter.setPen(QColor(TEXT))
        half = first.height() / 2
        side = (
            Qt.AlignmentFlag.AlignRight
            if first.center().x() < wrong.x() - _BESIDE
            else Qt.AlignmentFlag.AlignLeft
        )
        painter.drawText(first.adjusted(0, 0, 0, -half), side, chart.wrong.text)
        painter.setPen(QColor(SELL))
        painter.drawText(first.adjusted(0, half, 0, 0), side, chart.wrong_by)
        painter.setPen(QColor(BUY))
        for box, mark in zip(others, chart.compared, strict=True):
            painter.drawText(box, _CENTER, mark.text)
        self._draw_axis(painter, chart)

    def _draw_axis(self, painter: QPainter, chart: FindingChart) -> None:
        painter.setFont(self.font())
        painter.setPen(QColor(MUTED))
        top = self.height() - _AXIS
        places = [point.x for point in chart.points] + [chart.wrong.x]
        places += [mark.x for mark in chart.compared]
        if max(places) > min(places):
            for x, text in round_numbers(min(places), max(places), self.width() - 2 * _SIDE):
                middle = self.place(x, chart.limit).x()
                painter.drawText(QRectF(middle - 40, top + 4, 80, _ROW), _CENTER, text)
        painter.drawText(QRectF(0, top + 28, self.width(), _ROW), _CENTER, chart.axis)

    def _bold(self) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.DemiBold)
        return font

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._chart is None or not self._chart.points:
            return
        x = event.position().x()
        nearest = min(
            self._chart.points, key=lambda point: abs(self.place(point.x, point.y).x() - x)
        )
        self._hovered = nearest
        self.readout.show_at(self.place(nearest.x, nearest.y).toPoint(), *nearest.reading)
        self.update()

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._stop_reading()

    def _stop_reading(self) -> None:
        self._hovered = None
        self.readout.hide()
        self.update()


def _advance(font: QFont, text: str) -> int:
    return QFontMetrics(font).horizontalAdvance(text)


def _along(corners: Sequence[QPointF]) -> list[QPointF]:
    """Points close together on the lines between the corners."""
    return [
        start + (end - start) * (step / 24)
        for start, end in pairwise(corners)
        for step in range(25)
    ]


def _draw_dot(painter: QPainter, middle: QPointF, radius: float, color: str) -> None:
    """With an edge that keeps it apart from the lines behind it."""
    painter.setPen(QPen(QColor(BACKGROUND), 2))
    painter.setBrush(QColor(color))
    painter.drawEllipse(middle, radius + 1, radius + 1)
