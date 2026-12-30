"""The common part of the 2D charts."""

from abc import abstractmethod

import pyqtgraph as pg
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QFont, QGuiApplication, QMouseEvent, QPen

from vol_surface.view.readout import Readout
from vol_surface.view.style import BACKGROUND, MUTED


def curve_pen(color: str, width: float = 3) -> QPen:
    """For the lines that carry the data. Without the scale they get thin on a sharp screen."""
    pen: QPen = pg.mkPen(color, width=width * QGuiApplication.primaryScreen().devicePixelRatio())
    return pen


class HoverPlot(pg.PlotWidget):  # type: ignore[misc]
    """Reads out whatever the mouse is over. Can mark the spot price."""

    def __init__(self, bottom: str, left: str, left_axis: pg.AxisItem | None = None) -> None:
        super().__init__(
            background=BACKGROUND, axisItems={"left": left_axis} if left_axis else None
        )
        plot = self.getPlotItem()
        plot.setLabel("bottom", bottom, color=MUTED)
        plot.setLabel("left", left, color=MUTED)
        plot.hideButtons()
        plot.setMenuEnabled(False)
        plot.setMouseEnabled(x=False, y=False)  # a stray drag or scroll would lose the data
        for name in ("bottom", "left"):
            plot.getAxis(name).setPen(None)  # just the numbers, without a line or marks
            plot.getAxis(name).setTickPen(None)
            plot.getAxis(name).setTextPen(MUTED)
            plot.getAxis(name).setStyle(maxTickLevel=0)

        self.readout = Readout(self)
        self.spot = pg.InfiniteLine(
            angle=90,
            pen=pg.mkPen(MUTED, width=1, style=Qt.PenStyle.DashLine),
            label="Spot",
            labelOpts={"position": 0.95, "color": MUTED},
        )
        plot.addItem(self.spot)
        self._show_spot(None)

    def add_value(self, color: str) -> pg.TextItem:
        """A number written on the chart itself, above the place it is put at."""
        text = pg.TextItem(color=color, anchor=(0.5, 1.2))
        font = QFont(self.font())
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.Bold)
        text.setFont(font)
        text.setZValue(1)
        self.getPlotItem().addItem(text, ignoreBounds=True)
        return text

    @abstractmethod
    def _read(self, x: float) -> None:
        """Describe what is nearest to `x`, which can be anywhere along the bottom axis."""

    def _stop_reading(self) -> None:
        self.readout.hide()

    def _show_spot(self, spot: float | None) -> None:
        if spot is not None:
            self.spot.setValue(spot)
        self.spot.setVisible(spot is not None)

    def _on_screen(self, x: float, y: float) -> QPoint:
        point: QPointF = self.getPlotItem().vb.mapViewToScene(QPointF(x, y))
        return point.toPoint()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        super().mouseMoveEvent(event)
        self._read(float(self.getPlotItem().vb.mapSceneToView(event.position()).x()))

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._stop_reading()
