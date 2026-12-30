"""Charts of what options expect by each expiry."""

from abc import abstractmethod
from collections.abc import Sequence

import pyqtgraph as pg
from PySide6.QtCore import Qt

from vol_surface.interface_adapters.build_surface.state import OutlookState, SmileState
from vol_surface.view.hover_plot import HoverPlot
from vol_surface.view.style import ACCENT, BACKGROUND, CHOSEN, FAINT, MUTED

_MIN_SPAN = 5.0  # percentage points, so that a small change does not look like a big one


class OutlookPlot(HoverPlot):
    """Leaves out expiries without an outlook. Hover anywhere to read the nearest one."""

    def __init__(self, left: str) -> None:
        super().__init__("Years to expiry", left)
        self._expiries: list[tuple[SmileState, OutlookState]] = []
        self._crosshair = pg.InfiniteLine(angle=90, pen=pg.mkPen(FAINT, width=1))
        self.getPlotItem().addItem(self._crosshair)
        self._stop_reading()

    def show_outlooks(self, smiles: Sequence[SmileState], spot: float) -> None:
        self._stop_reading()
        self._expiries = [(smile, smile.outlook) for smile in smiles if smile.outlook is not None]
        self._draw(spot)

    @abstractmethod
    def _draw(self, spot: float) -> None: ...

    @abstractmethod
    def choose(self, smile: SmileState) -> None:
        """Mark the chosen expiry, in the colour it has on the other charts."""

    @abstractmethod
    def _describe(self, outlook: OutlookState) -> tuple[float, str]:
        """The height to put the readout at, and what it says."""

    def _read(self, x: float) -> None:
        if not self._expiries:
            return
        smile, outlook = min(self._expiries, key=lambda expiry: abs(expiry[0].years - x))
        self._crosshair.setValue(smile.years)
        self._crosshair.setVisible(True)
        height, text = self._describe(outlook)
        self.readout.show_at(
            self._on_screen(smile.years, height),
            text,
            smile.label,
            f"{smile.years:.2f} years to expiry",
        )

    def _stop_reading(self) -> None:
        super()._stop_reading()
        self._crosshair.setVisible(False)


class TermPlot(OutlookPlot):
    """Volatility at the forward price, by expiry."""

    def __init__(self) -> None:
        super().__init__("Implied volatility (%)")
        self.curve = pg.PlotDataItem(
            pen=pg.mkPen(ACCENT, width=2),
            symbol="o",
            symbolSize=8,
            symbolBrush=ACCENT,
            symbolPen=pg.mkPen(BACKGROUND, width=1),
            antialias=True,
        )
        self.chosen = pg.ScatterPlotItem(size=13, brush=CHOSEN, pen=pg.mkPen(BACKGROUND, width=2))
        for item in (self.curve, self.chosen):
            self.getPlotItem().addItem(item)

    def _draw(self, spot: float) -> None:
        volatilities = [outlook.volatility for _, outlook in self._expiries]
        self.curve.setData([smile.years for smile, _ in self._expiries], volatilities)
        if volatilities:
            low, high = min(volatilities), max(volatilities)
            spare = max(_MIN_SPAN - (high - low), 0) / 2
            box = self.getPlotItem().vb
            box.setXRange(0, self._expiries[-1][0].years, padding=0.05)
            box.setYRange(max(low - spare, 0), high + spare, padding=0.08)

    def choose(self, smile: SmileState) -> None:
        if smile.outlook is None:
            self.chosen.setData([], [])
        else:
            self.chosen.setData([smile.years], [smile.outlook.volatility])

    def _describe(self, outlook: OutlookState) -> tuple[float, str]:
        return outlook.volatility, f"{outlook.volatility:.2f}% volatility"


class RangePlot(OutlookPlot):
    """Where options expect the price to be, fanning out from today's."""

    def __init__(self) -> None:
        super().__init__("Price")
        edge = pg.mkPen(ACCENT, width=2)
        self.low = pg.PlotDataItem(pen=edge, antialias=True)
        self.high = pg.PlotDataItem(pen=edge, antialias=True)
        shade = pg.mkColor(ACCENT)
        shade.setAlphaF(0.18)
        self._today = pg.InfiniteLine(
            angle=0,
            pen=pg.mkPen(MUTED, width=1, style=Qt.PenStyle.DashLine),
            label="Spot",
            labelOpts={"position": 0.95, "color": MUTED},
        )
        self.chosen = pg.PlotDataItem(
            pen=pg.mkPen(CHOSEN, width=3),
            symbol="o",
            symbolSize=10,
            symbolBrush=CHOSEN,
            symbolPen=pg.mkPen(BACKGROUND, width=2),
        )
        for item in (
            pg.FillBetweenItem(self.low, self.high, brush=shade),
            self._today,
            self.low,
            self.high,
            self.chosen,
        ):
            self.getPlotItem().addItem(item)

    def _draw(self, spot: float) -> None:
        years = [0.0, *(smile.years for smile, _ in self._expiries)]
        self.low.setData(years, [spot, *(outlook.low for _, outlook in self._expiries)])
        self.high.setData(years, [spot, *(outlook.high for _, outlook in self._expiries)])
        self._today.setValue(spot)
        self.getPlotItem().autoRange()

    def choose(self, smile: SmileState) -> None:
        if smile.outlook is None:
            self.chosen.setData([], [])
        else:
            self.chosen.setData([smile.years] * 2, [smile.outlook.low, smile.outlook.high])

    def _describe(self, outlook: OutlookState) -> tuple[float, str]:
        return outlook.high, f"{outlook.low:,.2f} to {outlook.high:,.2f}"
