"""A 2D chart of one expiry's volatility smile, or of two to compare."""

import numpy as np
import pyqtgraph as pg
from PySide6.QtGui import QResizeEvent

from vol_surface.interface_adapters.build_surface.state import SmileState
from vol_surface.view.hover_plot import HoverPlot, curve_pen
from vol_surface.view.style import ACCENT, BACKGROUND, CHOSEN, COMPARED, FAINT

_NUMBER_ROOM = 26  # pixels
_MIDDLE = (0.2, 0.8)  # of the width. Closer to the ends, the numbers there are in the way


def _curve(color: str, symbol: str) -> pg.PlotDataItem:
    return pg.PlotDataItem(
        pen=curve_pen(color),
        symbol=symbol,
        symbolSize=6,
        symbolBrush=color,
        symbolPen=pg.mkPen(BACKGROUND, width=1),
        antialias=True,
    )


class SmilePlot(HoverPlot):
    """Hover anywhere to read the nearest strike.

    The numbers are written on a curve by itself. For two curves there is an axis instead.
    """

    def __init__(self) -> None:
        super().__init__("Strike", "Volatility (%)")
        self._smiles: tuple[SmileState, ...] = ()
        self.curve = _curve(CHOSEN, "o")
        self.compared = _curve(COMPARED, "s")
        self._crosshair = pg.InfiniteLine(angle=90, pen=pg.mkPen(FAINT, width=1))
        self._marker = pg.ScatterPlotItem(size=12, brush=ACCENT, pen=pg.mkPen(BACKGROUND, width=2))
        for item in (self._crosshair, self.compared, self.curve, self._marker):
            self.getPlotItem().addItem(item)
        self._values = [self.add_value(CHOSEN) for _ in range(3)]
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
        self.getPlotItem().showAxis("left", compared is not None)
        self._write_values(smile if compared is None else None, spot)
        self._fit()

    def _fit(self) -> None:
        """Show every point, with room above and below for the numbers."""
        if not self._smiles:
            return
        points = [point for one in self._smiles for point in one.volatilities]
        strikes = [strike for one in self._smiles for strike in one.strikes]
        box = self.getPlotItem().vb
        height = max(box.height(), 3 * _NUMBER_ROOM)
        box.setXRange(min(strikes), max(strikes), padding=0.06)
        box.setYRange(min(points), max(points), padding=_NUMBER_ROOM / (height - 2 * _NUMBER_ROOM))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_smiles"):  # the base class resizes itself while it is being made
            self._fit()

    def _write_values(self, smile: SmileState | None, spot: float) -> None:
        """At both ends, and close to the spot price. Always on the side the curve leaves free."""
        for text in self._values:
            text.setVisible(False)
        if smile is None:
            return
        strikes, heights = smile.strikes, smile.volatilities
        last = len(strikes) - 1
        middle = int(np.argmin(np.abs(np.array(strikes) - spot)))
        falls = heights[max(middle - 1, 0)] >= heights[min(middle + 1, last)]
        places: list[tuple[int, tuple[float, float]]] = [
            (0, (0, 1.2 if heights[0] >= heights[1] else -0.2)),
            (last, (1, 1.2 if heights[last] >= heights[last - 1] else -0.2)),
        ]
        share = (strikes[middle] - strikes[0]) / (strikes[last] - strikes[0])
        if _MIDDLE[0] < share < _MIDDLE[1]:
            places.append((middle, (-0.1 if falls else 1.1, 1.1)))
        for text, (index, anchor) in zip(self._values, places, strict=False):
            text.setText(f"{heights[index]:.1f}%")
            text.setAnchor(anchor)
            text.setPos(strikes[index], heights[index])
            text.setVisible(True)

    def clear_smile(self) -> None:
        self._stop_reading()
        self._smiles = ()
        self.curve.setData([], [])
        self.compared.setData([], [])
        self._write_values(None, 0)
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
