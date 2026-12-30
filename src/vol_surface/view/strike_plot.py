"""The common part of the 2D charts that have strikes along the bottom."""

from abc import abstractmethod

import pyqtgraph as pg
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from vol_surface.view.readout import Readout
from vol_surface.view.style import BORDER, CARD, MUTED


class StrikePlot(pg.PlotWidget):  # type: ignore[misc]
    """Marks the spot price, and reads out whatever the mouse is over."""

    def __init__(self, left_label: str, left_axis: pg.AxisItem | None = None) -> None:
        super().__init__(background=CARD, axisItems={"left": left_axis} if left_axis else None)
        plot = self.getPlotItem()
        plot.setLabel("bottom", "Strike", color=MUTED)
        plot.setLabel("left", left_label, color=MUTED)
        plot.showGrid(x=True, y=True, alpha=0.15)
        plot.hideButtons()
        plot.setMenuEnabled(False)
        plot.setMouseEnabled(x=False, y=False)  # a stray drag or scroll would lose the data
        for name in ("bottom", "left"):
            plot.getAxis(name).setPen(BORDER)
            plot.getAxis(name).setTextPen(MUTED)
            plot.getAxis(name).setStyle(maxTickLevel=0)  # grid lines only where there is a label

        self.readout = Readout(self)
        self.spot = pg.InfiniteLine(
            angle=90,
            pen=pg.mkPen(MUTED, width=1, style=Qt.PenStyle.DashLine),
            label="Spot",
            labelOpts={"position": 0.95, "color": MUTED},
        )
        plot.addItem(self.spot)

    @abstractmethod
    def _read(self, strike: float) -> None:
        """Describe what is nearest to `strike`, which can be anywhere along the axis."""

    def _stop_reading(self) -> None:
        self.readout.hide()

    def _show_spot(self, spot: float | None) -> None:
        if spot is not None:
            self.spot.setValue(spot)
        self.spot.setVisible(spot is not None)

    def _on_screen(self, strike: float, height: float) -> QPoint:
        point: QPointF = self.getPlotItem().vb.mapViewToScene(QPointF(strike, height))
        return point.toPoint()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        super().mouseMoveEvent(event)
        self._read(float(self.getPlotItem().vb.mapSceneToView(event.position()).x()))

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._stop_reading()
