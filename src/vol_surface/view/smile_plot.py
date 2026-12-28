"""A 2D chart of one expiry's volatility smile."""

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QEvent, QPointF
from PySide6.QtGui import QMouseEvent

from vol_surface.interface_adapters.build_surface.state import SmileState
from vol_surface.view.readout import Readout
from vol_surface.view.style import ACCENT, BORDER, CARD, MUTED, TEXT


class SmilePlot(pg.PlotWidget):  # type: ignore[misc]
    """Hover anywhere to read the nearest strike."""

    def __init__(self) -> None:
        super().__init__(background=CARD)
        plot = self.getPlotItem()
        plot.setLabel("bottom", "Strike", color=MUTED)
        plot.setLabel("left", "Implied volatility (%)", color=MUTED)
        plot.showGrid(x=True, y=True, alpha=0.15)
        plot.hideButtons()
        plot.setMenuEnabled(False)
        plot.setMouseEnabled(x=False, y=False)  # a stray drag or scroll would lose the smile
        for name in ("bottom", "left"):
            plot.getAxis(name).setPen(BORDER)
            plot.getAxis(name).setTextPen(MUTED)
            plot.getAxis(name).setStyle(maxTickLevel=0)  # grid lines only where there is a label

        self.curve = pg.PlotDataItem(
            pen=pg.mkPen(ACCENT, width=2),
            symbol="o",
            symbolSize=8,
            symbolBrush=ACCENT,
            symbolPen=pg.mkPen(CARD, width=1),
            antialias=True,
        )
        self._crosshair = pg.InfiniteLine(angle=90, pen=pg.mkPen(BORDER, width=1))
        self._marker = pg.ScatterPlotItem(size=12, brush=TEXT, pen=pg.mkPen(CARD, width=2))
        self.readout = Readout(self)
        self._spot = pg.InfiniteLine(
            angle=90,
            pen=pg.mkPen(MUTED, width=1, style=pg.QtCore.Qt.PenStyle.DashLine),
            label="Spot",
            labelOpts={"position": 0.95, "color": MUTED},
        )
        for item in (self._spot, self._crosshair, self.curve, self._marker):
            plot.addItem(item)
        self.clear_smile()

    def show_smile(self, smile: SmileState, spot: float) -> None:
        self._stop_reading()
        self.curve.setData(smile.strikes, smile.volatilities)
        self._spot.setValue(spot)
        self._spot.setVisible(True)
        self.getPlotItem().autoRange()

    def clear_smile(self) -> None:
        self._stop_reading()
        self.curve.setData([], [])
        self._spot.setVisible(False)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        super().mouseMoveEvent(event)
        self._read(event.position())

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._stop_reading()

    def _read(self, mouse: QPointF) -> None:
        strikes, volatilities = self.curve.getData()
        if strikes is None or not len(strikes):
            return
        box = self.getPlotItem().vb
        nearest = np.argmin(np.abs(strikes - box.mapSceneToView(mouse).x()))
        strike, volatility = float(strikes[nearest]), float(volatilities[nearest])
        self._crosshair.setValue(strike)
        self._crosshair.setVisible(True)
        self._marker.setData([strike], [volatility])
        point = box.mapViewToScene(QPointF(strike, volatility)).toPoint()
        self.readout.show_at(point, f"{volatility:.2f}% volatility", f"Strike {strike:,.2f}")

    def _stop_reading(self) -> None:
        self.readout.hide()
        self._crosshair.setVisible(False)
        self._marker.setData([], [])
