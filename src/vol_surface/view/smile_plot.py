"""A 2D chart of one expiry's volatility smile, or of two to compare."""

import numpy as np
import pyqtgraph as pg

from vol_surface.interface_adapters.build_surface.state import SmileState
from vol_surface.view.hover_plot import HoverPlot
from vol_surface.view.style import ACCENT, BACKGROUND, CHOSEN, COMPARED, FAINT


def _curve(color: str, symbol: str) -> pg.PlotDataItem:
    return pg.PlotDataItem(
        pen=pg.mkPen(color, width=2),
        symbol=symbol,
        symbolSize=8,
        symbolBrush=color,
        symbolPen=pg.mkPen(BACKGROUND, width=1),
        antialias=True,
    )


class SmilePlot(HoverPlot):
    """Hover anywhere to read the nearest strike."""

    def __init__(self) -> None:
        super().__init__("Strike", "Implied volatility (%)")
        self._smiles: tuple[SmileState, ...] = ()
        self.curve = _curve(CHOSEN, "o")
        self.compared = _curve(COMPARED, "s")
        self._crosshair = pg.InfiniteLine(angle=90, pen=pg.mkPen(FAINT, width=1))
        self._marker = pg.ScatterPlotItem(size=12, brush=ACCENT, pen=pg.mkPen(BACKGROUND, width=2))
        for item in (self._crosshair, self.compared, self.curve, self._marker):
            self.getPlotItem().addItem(item)
        self.clear_smile()

    def show_smile(
        self, smile: SmileState, spot: float, compared: SmileState | None = None
    ) -> None:
        self._stop_reading()
        self._smiles = (smile,) if compared is None else (smile, compared)
        self.curve.setData(smile.strikes, smile.volatilities)
        if compared is None:
            self.compared.setData([], [])
        else:
            self.compared.setData(compared.strikes, compared.volatilities)
        self._show_spot(spot)
        self.getPlotItem().autoRange()

    def clear_smile(self) -> None:
        self._stop_reading()
        self._smiles = ()
        self.curve.setData([], [])
        self.compared.setData([], [])
        self._show_spot(None)

    def _read(self, x: float) -> None:
        if not self._smiles:
            return
        strikes = np.unique(np.concatenate([smile.strikes for smile in self._smiles]))
        strike = float(strikes[np.argmin(np.abs(strikes - x))])
        found = [
            (smile.label, smile.volatilities[smile.strikes.index(strike)])
            for smile in self._smiles
            if strike in smile.strikes  # the other expiry may not have it
        ]
        self._crosshair.setValue(strike)
        self._crosshair.setVisible(True)
        self._marker.setData([strike] * len(found), [volatility for _, volatility in found])

        point = self._on_screen(strike, max(volatility for _, volatility in found))
        if len(self._smiles) == 1:
            value, details = f"{found[0][1]:.2f}% volatility", [f"Strike {strike:,.2f}"]
        else:
            value = f"Strike {strike:,.2f}"
            at_strike = dict(found)
            details = [
                f"{smile.label}: {at_strike[smile.label]:.2f}%"
                if smile.label in at_strike
                else f"{smile.label}: no quote used"
                for smile in self._smiles
            ]
        self.readout.show_at(point, value, *details)

    def _stop_reading(self) -> None:
        super()._stop_reading()
        self._crosshair.setVisible(False)
        self._marker.setData([], [])
