"""A chart of volatility at the forward price, by expiry."""

from collections.abc import Sequence

import pyqtgraph as pg

from vol_surface.interface_adapters.build_surface.state import SmileState
from vol_surface.view.hover_plot import HoverPlot, curve_pen
from vol_surface.view.style import ACCENT, BACKGROUND, CHOSEN, FAINT

_MIN_SPAN = 5.0  # percentage points, so that a small change does not look like a big one


class TermPlot(HoverPlot):
    """Leaves out expiries without an outlook. Hover anywhere to read the nearest one."""

    def __init__(self) -> None:
        super().__init__("Years to expiry", "Volatility (%)")
        self._expiries: list[tuple[SmileState, float]] = []  # with their volatilities
        self._crosshair = pg.InfiniteLine(angle=90, pen=pg.mkPen(FAINT, width=1))
        self.curve = pg.PlotDataItem(
            pen=curve_pen(ACCENT),
            symbol="o",
            symbolSize=8,
            symbolBrush=ACCENT,
            symbolPen=pg.mkPen(BACKGROUND, width=1),
            antialias=True,
        )
        self.chosen = pg.ScatterPlotItem(size=13, brush=CHOSEN, pen=pg.mkPen(BACKGROUND, width=2))
        self._value = self.add_value(CHOSEN)
        for item in (self._crosshair, self.curve, self.chosen):
            self.getPlotItem().addItem(item)
        self._stop_reading()

    def show_outlooks(self, smiles: Sequence[SmileState]) -> None:
        self._stop_reading()
        self._expiries = [(smile, smile.outlook.volatility) for smile in smiles if smile.outlook]
        volatilities = [volatility for _, volatility in self._expiries]
        self.curve.setData([smile.years for smile, _ in self._expiries], volatilities)
        if volatilities:
            low, high = min(volatilities), max(volatilities)
            spare = max(_MIN_SPAN - (high - low), 0) / 2
            box = self.getPlotItem().vb
            box.setXRange(0, self._expiries[-1][0].years, padding=0.08)
            box.setYRange(max(low - spare, 0), high + spare, padding=0.12)

    def choose(self, smile: SmileState) -> None:
        """Mark the chosen expiry, in the colour it has on the other charts."""
        self._value.setVisible(smile.outlook is not None)
        if smile.outlook is None:
            self.chosen.setData([], [])
            return
        volatility = smile.outlook.volatility
        self.chosen.setData([smile.years], [volatility])
        self._value.setText(f"{volatility:.1f}%")
        self._value.setPos(smile.years, volatility)

    def _read(self, x: float) -> None:
        if not self._expiries:
            return
        smile, volatility = min(self._expiries, key=lambda expiry: abs(expiry[0].years - x))
        self._crosshair.setValue(smile.years)
        self._crosshair.setVisible(True)
        self.readout.show_at(
            self._on_screen(smile.years, volatility),
            f"{volatility:.2f}% volatility",
            smile.label,
            f"{smile.years:.2f} years to expiry",
        )

    def _stop_reading(self) -> None:
        super()._stop_reading()
        self._crosshair.setVisible(False)
