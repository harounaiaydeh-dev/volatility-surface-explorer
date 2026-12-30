"""Drawings of what the screens will show, for while there is nothing to show yet.

The shapes are made up, which is why they have no numbers.
"""

import math
from itertools import pairwise

import pyqtgraph as pg
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from vol_surface.view.style import ACCENT, BACKGROUND, CALLS, LINE, MUTED, PUTS, SURFACE_RAMP

_STRIKES, _DATES = 26, 14  # tiles of the surface in each direction


def draw_bars(painter: QPainter, area: QRectF) -> None:
    """Calls above puts, most of them near the middle."""
    count, gap = 17, 8.0
    step = area.width() / count
    width = min(step * 0.42, 18)
    middle = area.top() + area.height() * 0.55
    painter.setPen(Qt.PenStyle.NoPen)
    for i in range(count):
        x = area.left() + (i + 0.5) * step
        uneven = 1 + 0.22 * math.sin(i * 2.4)
        up = 0.50 * uneven * math.exp(-(((i - 9.4) / 3.4) ** 2))
        down = 0.36 * uneven * math.exp(-(((i - 6.6) / 3.6) ** 2))
        for color, share, top in ((CALLS, up, True), (PUTS, down, False)):
            height = max(share * area.height(), 3)
            y = middle - gap / 2 - height if top else middle + gap / 2
            painter.setBrush(QColor(color))
            radius = min(width, height) / 2
            painter.drawRoundedRect(QRectF(x - width / 2, y, width, height), radius, radius)


def draw_surface(painter: QPainter, area: QRectF) -> None:
    """High at low strikes, and steepest for the nearest dates."""
    strikes = [i / _STRIKES for i in range(_STRIKES + 1)]
    dates = [i / _DATES for i in range(_DATES + 1)]
    corners = [_seen(strike, date) for strike in strikes for date in dates]
    left, right = min(x for x, _ in corners), max(x for x, _ in corners)
    top, bottom = min(y for _, y in corners), max(y for _, y in corners)
    scale = min(area.width() / (right - left), area.height() / (bottom - top))
    middle = area.center() - QPointF(left + right, top + bottom) * scale / 2

    def place(strike: float, date: float) -> QPointF:
        return middle + QPointF(*_seen(strike, date)) * scale

    low = min(_height(strike, date) for strike in strikes for date in dates)
    high = _height(0, 0)
    ramp = pg.ColorMap(None, [pg.mkColor(color) for color in SURFACE_RAMP])
    for late, early in pairwise(reversed(dates)):  # the nearest dates cover what is behind them
        for one, next_one in pairwise(strikes):
            color = ramp.map(((_height(one, early) - low) / (high - low)) ** 0.55, "qcolor")
            painter.setBrush(color)
            painter.setPen(QPen(color.darker(130), 0.8))
            tile = [(one, late), (next_one, late), (next_one, early), (one, early)]
            painter.drawPolygon(QPolygonF([place(*corner) for corner in tile]))


def _height(strike: float, date: float) -> float:
    steep = 0.35 + 0.65 * math.pow(1 - date, 1.6)
    return 1.5 * steep * (strike - 0.72) ** 2 + 0.12 * date


def _seen(strike: float, date: float) -> tuple[float, float]:
    """Where a point is, seen from the front right and a little above."""
    turn, tilt = math.radians(28), math.radians(24)
    x, away = strike * 1.15, date * 0.95
    across = x * math.cos(turn) - away * math.sin(turn)
    behind = x * math.sin(turn) + away * math.cos(turn)
    return across, -behind * math.sin(tilt) - _height(strike, date) * math.cos(tilt)


def draw_misfit(painter: QPainter, area: QRectF) -> None:
    """Prices along a curve, with one that does not belong there."""
    count, wrong = 10, 6
    painter.setBrush(Qt.BrushStyle.NoBrush)

    def place(i: float) -> QPointF:
        y = 0.12 + 0.78 * (1 - math.exp(-2.1 * i / (count - 1))) / (1 - math.exp(-2.1))
        return QPointF(
            area.left() + (0.04 + 0.92 * i / (count - 1)) * area.width(),
            area.top() + y * area.height(),
        )

    painter.setPen(QPen(QColor(LINE), 2))
    painter.drawPolyline(QPolygonF([place(i / 8) for i in range(8 * (count - 1) + 1)]))
    painter.setPen(QPen(QColor(BACKGROUND), 6))
    painter.setBrush(QColor(MUTED))
    for i in range(count):
        if i != wrong:
            painter.drawEllipse(place(i), 8, 8)
    right = place(wrong)
    dot = right - QPointF(0, 0.34 * area.height())
    painter.setPen(QPen(QColor(ACCENT), 3))
    painter.drawLine(dot, right)
    painter.setBrush(QColor(BACKGROUND))
    painter.drawEllipse(right, 7, 7)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(ACCENT))
    painter.drawEllipse(dot, 14, 14)
