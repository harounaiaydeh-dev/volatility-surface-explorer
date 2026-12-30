"""A chart of how much one expiry's calls and puts are traded or held."""

import itertools
import math
from collections.abc import Callable, Sequence

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from vol_surface.interface_adapters.load_chain.state import QuoteState, StrikeState
from vol_surface.view.date_line import labels_that_fit
from vol_surface.view.readout import Readout
from vol_surface.view.style import CALLS, MUTED, PUTS, RAISED, TEXT

_SIDE = 36  # pixels left and right, for half of a number
_ROOM = 30  # above and below the bars, for the highest number
_AXIS = 48  # at the bottom, for the strikes and the words below today's price
_MIDDLE = 10  # between calls and puts
_THINNEST, _WIDEST = 2, 20  # a bar
_LOWEST = 3  # for a bar that stands for anything at all
_BETWEEN_NUMBERS = 72  # at least this far apart
_CENTER = Qt.AlignmentFlag.AlignCenter
_PRICE_NOW = "price now"


def round_step(least: float) -> float:
    """The smallest of 1, 2, 5, 10, 20, 50 and so on that is not below `least`."""
    power = 10.0 ** math.floor(math.log10(least))
    return next(factor * power for factor in (1, 2, 5, 10) if factor * power >= least)


class ChainPlot(QWidget):
    """Calls go up and puts go down from each strike. Hover anywhere to read the nearest one."""

    def __init__(self) -> None:
        super().__init__()
        self._strikes: tuple[StrikeState, ...] = ()
        self._spot = 0.0
        self.calls: list[int] = []  # one count per strike, 0 if there is no quote
        self.puts: list[int] = []
        self._hovered = -1
        self.readout = Readout(self)
        self.setMinimumHeight(220)
        self.setMouseTracking(True)
        self.setAccessibleName("Calls and puts by strike")

    def show_strikes(
        self, strikes: tuple[StrikeState, ...], spot: float, count: Callable[[QuoteState], int]
    ) -> None:
        """`count` picks the figure that the bars stand for."""
        self._stop_reading()
        self._strikes, self._spot = strikes, spot
        self.calls = [count(strike.call) if strike.call else 0 for strike in strikes]
        self.puts = [count(strike.put) if strike.put else 0 for strike in strikes]
        self.update()

    def clear_strikes(self) -> None:
        self.show_strikes((), 0.0, lambda _: 0)

    def _ends(self) -> tuple[float, float]:
        """The prices at the left and right end."""
        prices = [self._spot, *(strike.strike for strike in self._strikes)]
        low, high = min(prices), max(prices)
        return (low, high) if high > low else (low - 1, high + 1)

    def place(self, price: float) -> float:
        """How far along a price is, in pixels."""
        low, high = self._ends()
        return _SIDE + (self.width() - 2 * _SIDE) * (price - low) / (high - low)

    def _gap(self) -> float:
        """The least distance between two strikes, in pixels."""
        places = [self.place(strike.strike) for strike in self._strikes]
        gaps = [after - before for before, after in itertools.pairwise(places)]
        return min(gaps, default=float(self.width()))

    def bars(self) -> list[tuple[QRectF, QRectF]]:
        """The call and the put at each strike. One without contracts has no height."""
        gap = self._gap()
        # Slim where there is room, and still thick enough to see where there is not.
        width = min(max(0.3 * gap, min(0.7 * gap, 10), _THINNEST), _WIDEST)
        most_calls, most_puts = max(self.calls, default=0), max(self.puts, default=0)
        room = self.height() - _AXIS - 2 * _ROOM - _MIDDLE
        unit = room / max(most_calls + most_puts, 1)  # the same for both, so they compare
        bottom = _ROOM + most_calls * unit  # where calls start, and puts a little below
        pairs = []
        for strike, calls, puts in zip(self._strikes, self.calls, self.puts, strict=True):
            left = self.place(strike.strike) - width / 2
            up = max(calls * unit, _LOWEST) if calls else 0.0
            down = max(puts * unit, _LOWEST) if puts else 0.0
            pairs.append(
                (
                    QRectF(left, bottom - up, width, up),
                    QRectF(left, bottom + _MIDDLE, width, down),
                )
            )
        return pairs

    def paintEvent(self, _: QPaintEvent) -> None:
        if not self._strikes:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        axis = self.height() - _AXIS
        painter.setPen(Qt.PenStyle.NoPen)
        if self._hovered >= 0:
            reach = max(min(self._gap(), 2.0 * _WIDEST), 8) / 2
            middle = self.place(self._strikes[self._hovered].strike)
            painter.setBrush(QColor(RAISED))
            painter.drawRoundedRect(QRectF(middle - reach, 0, 2 * reach, axis), 8, 8)

        pairs = self.bars()
        painter.setFont(self._font(16, QFont.Weight.Bold))
        names = self._names(painter.fontMetrics(), pairs)
        spot = self.place(self._spot)
        above, below = (box.left() <= spot <= box.right() for box, _ in names)
        painter.setPen(QPen(QColor(MUTED), 1, Qt.PenStyle.DotLine))
        # Not through the numbers above and below the bars.
        painter.drawLine(
            QPointF(spot, _ROOM if above else 0), QPointF(spot, axis - (_ROOM if below else 0))
        )
        painter.setPen(Qt.PenStyle.NoPen)
        for side, color in ((0, CALLS), (1, PUTS)):
            painter.setBrush(QColor(color))
            for pair in pairs:
                bar = pair[side]
                radius = min(bar.width(), bar.height()) / 2
                painter.drawRoundedRect(bar, radius, radius)
        painter.setPen(QColor(TEXT))
        for box, text in names:
            painter.drawText(box, _CENTER, text)
        self._draw_axis(painter, axis)

    def _names(
        self, metrics: QFontMetrics, pairs: Sequence[tuple[QRectF, QRectF]]
    ) -> list[tuple[QRectF, str]]:
        """What to write at the longest bar of either side: how many there are, and of what."""
        names = []
        for side, counts, name in ((0, self.calls, "call"), (1, self.puts, "put")):
            most = max(counts)
            bar = pairs[counts.index(most)][side]
            text = f"{most:,} {name}{'' if most == 1 else 's'}" if most else ""
            width = metrics.horizontalAdvance(text) + 2
            left = min(max(bar.center().x() - width / 2, 0), self.width() - width)
            top = bar.top() - _ROOM + 2 if side == 0 else bar.bottom() + 2
            names.append((QRectF(left, top, width, _ROOM - 4), text))
        return names

    def _draw_axis(self, painter: QPainter, top: float) -> None:
        """Round prices along the bottom, as far as today's price leaves room for them."""
        low, high = self._ends()
        step = round_step(_BETWEEN_NUMBERS * (high - low) / (self.width() - 2 * _SIDE))
        decimals = 0 if step >= 1 else 2
        prices = [index * step for index in range(math.ceil(low / step), int(high / step) + 1)]
        texts = [f"{price:,.{decimals}f}" for price in prices]
        now = f"{self._spot:,.2f}".removesuffix(".00")
        prices.append(self._spot)
        texts.append(now)

        painter.setFont(self._font(15, QFont.Weight.Bold))  # the widest it gets
        spans = []
        for price, text in zip(prices, [*texts[:-1], _PRICE_NOW], strict=True):
            half = painter.fontMetrics().horizontalAdvance(text) / 2 + 2
            # Kept inside, or half of it would be missing when the price is at an end.
            middle = min(max(self.place(price), half), self.width() - half)
            spans.append((middle - half, middle + half))
        last = len(prices) - 1
        for index in labels_that_fit(spans, [last, *range(last)]):
            begin, end = spans[index]
            is_now = index == last
            painter.setFont(self._font(15, QFont.Weight.Bold if is_now else QFont.Weight.Normal))
            painter.setPen(QColor(TEXT if is_now else MUTED))
            painter.drawText(QRectF(begin, top + 4, end - begin, 22), _CENTER, texts[index])
            if is_now:
                painter.setFont(self._font(15, QFont.Weight.DemiBold))
                painter.drawText(QRectF(begin, top + 25, end - begin, 20), _CENTER, _PRICE_NOW)

    def _font(self, size: int, weight: QFont.Weight) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(size)
        font.setWeight(weight)
        return font

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._strikes:
            return
        x = event.position().x()
        places = [self.place(strike.strike) for strike in self._strikes]
        index = min(range(len(places)), key=lambda i: abs(places[i] - x))
        if index != self._hovered:
            self._hovered = index
            self.update()
        nearest = self._strikes[index]
        self.readout.show_at(
            QPointF(places[index], self.bars()[index][0].top()).toPoint(),
            f"Strike {nearest.strike:,.2f}",
            nearest.call.summary if nearest.call else "Call: no reliable quote",
            nearest.put.summary if nearest.put else "Put: no reliable quote",
            clear=_WIDEST // 2,
        )

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._stop_reading()

    def _stop_reading(self) -> None:
        self._hovered = -1
        self.readout.hide()
        self.update()
