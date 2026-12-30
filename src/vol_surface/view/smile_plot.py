"""A 2D chart of one expiry's volatility smile."""

import numpy as np
import pyqtgraph as pg

from vol_surface.interface_adapters.build_surface.state import SmileState
from vol_surface.view.strike_plot import StrikePlot
from vol_surface.view.style import BORDER, CARD, SMILE, TEXT


class SmilePlot(StrikePlot):
    """Hover anywhere to read the nearest strike."""

    def __init__(self) -> None:
        super().__init__("Implied volatility (%)")
        self.curve = pg.PlotDataItem(
            pen=pg.mkPen(SMILE, width=2),
            symbol="o",
            symbolSize=8,
            symbolBrush=SMILE,
            symbolPen=pg.mkPen(CARD, width=1),
            antialias=True,
        )
        self._crosshair = pg.InfiniteLine(angle=90, pen=pg.mkPen(BORDER, width=1))
        self._marker = pg.ScatterPlotItem(size=12, brush=TEXT, pen=pg.mkPen(CARD, width=2))
        for item in (self._crosshair, self.curve, self._marker):
            self.getPlotItem().addItem(item)
        self.clear_smile()

    def show_smile(self, smile: SmileState, spot: float) -> None:
        self._stop_reading()
        self.curve.setData(smile.strikes, smile.volatilities)
        self._show_spot(spot)
        self.getPlotItem().autoRange()

    def clear_smile(self) -> None:
        self._stop_reading()
        self.curve.setData([], [])
        self._show_spot(None)

    def _read(self, strike: float) -> None:
        strikes, volatilities = self.curve.getData()
        if strikes is None or not len(strikes):
            return
        nearest = np.argmin(np.abs(strikes - strike))
        strike, volatility = float(strikes[nearest]), float(volatilities[nearest])
        self._crosshair.setValue(strike)
        self._crosshair.setVisible(True)
        self._marker.setData([strike], [volatility])
        self.readout.show_at(
            self._on_screen(strike, volatility),
            f"{volatility:.2f}% volatility",
            f"Strike {strike:,.2f}",
        )

    def _stop_reading(self) -> None:
        super()._stop_reading()
        self._crosshair.setVisible(False)
        self._marker.setData([], [])
