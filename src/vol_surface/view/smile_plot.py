"""A 2D chart of one expiry's volatility smile."""

import pyqtgraph as pg

from vol_surface.interface_adapters.build_surface.state import SmileState
from vol_surface.view.style import ACCENT, BORDER, CARD, MUTED


def _tip(x: float, y: float, data: object) -> str:
    return f"Strike {x:,.2f}\nVolatility {y:.2f}%"


class SmilePlot(pg.PlotWidget):  # type: ignore[misc]
    """Hover over a point to read its strike and volatility."""

    def __init__(self) -> None:
        super().__init__(background=CARD)
        plot = self.getPlotItem()
        plot.setLabel("bottom", "Strike", color=MUTED)
        plot.setLabel("left", "Implied volatility (%)", color=MUTED)
        plot.showGrid(x=True, y=True, alpha=0.15)
        plot.hideButtons()
        plot.setMenuEnabled(False)
        for name in ("bottom", "left"):
            plot.getAxis(name).setPen(BORDER)
            plot.getAxis(name).setTextPen(MUTED)

        self.curve = pg.PlotDataItem(
            pen=pg.mkPen(ACCENT, width=2),
            symbol="o",
            symbolSize=8,
            symbolBrush=ACCENT,
            symbolPen=pg.mkPen(CARD, width=1),
            antialias=True,
        )
        self.curve.scatter.setData(hoverable=True, tip=_tip, hoverSize=12)
        self._spot = pg.InfiniteLine(
            angle=90,
            pen=pg.mkPen(MUTED, width=1, style=pg.QtCore.Qt.PenStyle.DashLine),
            label="Spot",
            labelOpts={"position": 0.95, "color": MUTED},
        )
        plot.addItem(self._spot)
        plot.addItem(self.curve)
        self.clear_smile()

    def show_smile(self, smile: SmileState, spot: float) -> None:
        self.curve.setData(smile.strikes, smile.volatilities)
        self._spot.setValue(spot)
        self._spot.setVisible(True)
        self.getPlotItem().autoRange()

    def clear_smile(self) -> None:
        self.curve.setData([], [])
        self._spot.setVisible(False)
