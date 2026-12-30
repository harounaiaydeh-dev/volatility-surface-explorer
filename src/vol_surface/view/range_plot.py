"""Where options expect the price to be, fanning out from today's."""

from collections.abc import Sequence

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget

from vol_surface.interface_adapters.build_surface.state import OutlookState, SmileState
from vol_surface.view.date_line import DateLine
from vol_surface.view.readout import Readout
from vol_surface.view.style import ACCENT, BACKGROUND, CHOSEN, MUTED, SURFACE_RAMP, TEXT

_ROOM = 28  # pixels above and below, for a price
_FURTHEST = 0.7  # opacity of the shade at the last expiry


class RangePlot(QWidget):
    """Stands right above a line of dates, and shares it as its axis."""

    def __init__(self, dates: DateLine) -> None:
        super().__init__()
        self._dates = dates
        self._dates.changed.connect(self.update)
        self._smiles: Sequence[SmileState] = ()
        self._known: list[tuple[float, OutlookState]] = []  # years to expiry, and its range
        self._spot = 0.0
        self.readout = Readout(self)
        self.setMinimumHeight(104)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def show_outlooks(self, smiles: Sequence[SmileState], spot: float) -> None:
        """Skips the expiries without an outlook."""
        self._stop_reading()
        self._smiles, self._spot = smiles, spot
        self._known = [(smile.years, smile.outlook) for smile in smiles if smile.outlook]
        self.update()

    def _height(self, price: float) -> float:
        """How far down a price is, in pixels."""
        top = max(outlook.high for _, outlook in self._known)
        bottom = min(outlook.low for _, outlook in self._known)
        share = (top - price) / (top - bottom) if top > bottom else 0.5
        return _ROOM + share * (self.height() - 2 * _ROOM)

    def edges(self) -> tuple[list[QPointF], list[QPointF]]:
        """The lower and the upper edge of the range, from today's price on."""
        start = QPointF(self._dates.place(0), self._height(self._spot))
        low, high = [start], [start]
        for years, outlook in self._known:
            x = self._dates.place(years)
            low.append(QPointF(x, self._height(outlook.low)))
            high.append(QPointF(x, self._height(outlook.high)))
        return low, high

    def paintEvent(self, _: QPaintEvent) -> None:
        if not self._known:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        low, high = self.edges()

        shade = QLinearGradient(low[0], QPointF(low[-1].x(), low[0].y()))
        for stop in (0.0, 1.0):
            color = QColor(SURFACE_RAMP[0])
            color.setAlphaF(stop * _FURTHEST)
            shade.setColorAt(stop, color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shade)
        painter.drawPolygon(QPolygonF([*high, *reversed(low)]))
        painter.setPen(QPen(QColor(MUTED), 1, Qt.PenStyle.DotLine))
        painter.drawLine(low[0], QPointF(low[-1].x(), low[0].y()))
        painter.setPen(QPen(QColor(ACCENT), 2))
        painter.drawPolyline(low)
        painter.drawPolyline(high)

        font = QFont(self.font())
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        taken = self._draw_chosen(painter)
        text = f"{self._spot:,.2f} now"
        width = painter.fontMetrics().horizontalAdvance(text)
        # Left out if the chosen date is so near that its prices are in the way.
        beside = QRectF(low[0].x(), low[0].y() - _ROOM - 6, width + 2, _ROOM)
        if not beside.intersects(taken):
            painter.setPen(QColor(TEXT))
            painter.drawText(beside, Qt.AlignmentFlag.AlignLeft, text)

    def _draw_chosen(self, painter: QPainter) -> QRectF:
        """Mark the chosen date with its two prices. Returns the space that this took up."""
        index = self._dates.index
        outlook = self._smiles[index].outlook if 0 <= index < len(self._smiles) else None
        if outlook is None:
            return QRectF()
        x = self._dates.place(self._smiles[index].years)
        top, bottom = QPointF(x, self._height(outlook.high)), QPointF(x, self._height(outlook.low))
        painter.setPen(QPen(QColor(CHOSEN), 3))
        painter.drawLine(top, bottom)
        painter.setBrush(QColor(CHOSEN))
        for point, price, offset in ((top, outlook.high, -_ROOM), (bottom, outlook.low, 6)):
            painter.setPen(QPen(QColor(BACKGROUND), 2))
            painter.drawEllipse(point, 6, 6)
            painter.setPen(QColor(CHOSEN))
            text = f"{price:,.2f}"
            width = painter.fontMetrics().horizontalAdvance(text) + 2
            left = min(max(x - width / 2, 0), self.width() - width)
            box = QRectF(left, point.y() + offset, width, _ROOM - 6)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        half = painter.fontMetrics().horizontalAdvance(f"{outlook.high:,.2f}") / 2 + 8
        return QRectF(x - half, 0, 2 * half, self.height())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        index = self._dates.nearest(event.position().x())
        self._dates.hover(index)
        outlook = self._smiles[index].outlook if self._smiles else None
        if outlook is None:
            self.readout.hide()
            return
        smile = self._smiles[index]
        point = QPointF(self._dates.place(smile.years), event.position().y())
        self.readout.show_at(
            point.toPoint(), f"{outlook.low:,.2f} to {outlook.high:,.2f}", smile.label
        )

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._stop_reading()

    def _stop_reading(self) -> None:
        self.readout.hide()
        self._dates.hover(-1)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dates.choose(self._dates.nearest(event.position().x()))
