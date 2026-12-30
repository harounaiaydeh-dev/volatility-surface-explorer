"""What an option is worth at each stock price, today and on the expiry date."""

import numpy as np
import pyqtgraph as pg
from PySide6.QtGui import QBrush, QColor, QLinearGradient

from vol_surface.interface_adapters.price_option.state import ValueState
from vol_surface.view.hover_plot import HoverPlot, curve_pen
from vol_surface.view.style import ACCENT, BACKGROUND, CHOSEN, FAINT, SURFACE_RAMP

_NAMES_AT = (0.7, 0.85)  # of the width, towards the side where the option gains


class ValuePlot(HoverPlot):
    """Hover anywhere to read both values there."""

    def __init__(self) -> None:
        super().__init__("Stock price", "")
        plot = self.getPlotItem()
        plot.hideAxis("left")
        self.setMinimumHeight(180)
        policy = self.sizePolicy()
        policy.setRetainSizeWhenHidden(True)  # so that nothing moves when there is no price
        self.setSizePolicy(policy)

        self._values: ValueState | None = None
        self.today = pg.PlotDataItem(pen=curve_pen(CHOSEN), antialias=True)
        self.at_expiry = pg.PlotDataItem(pen=curve_pen(ACCENT, 2), antialias=True)
        self._between = pg.FillBetweenItem(self.at_expiry, self.today)
        self._crosshair = pg.InfiniteLine(angle=90, pen=pg.mkPen(FAINT, width=1))
        ring = pg.mkPen(BACKGROUND, width=2)
        self._read_points = pg.ScatterPlotItem(size=10, pen=ring)
        self.current = pg.ScatterPlotItem(size=14, brush=CHOSEN, pen=ring)
        for item in (
            self._between,
            self._crosshair,
            self.at_expiry,
            self.today,
            self._read_points,
            self.current,
        ):
            plot.addItem(item)
        self._price = self.add_value(CHOSEN)
        self._names = [self.add_value(CHOSEN), self.add_value(ACCENT)]
        self._names[0].setText("Worth today")
        self._names[1].setText("Worth at expiry")
        self.show_values(None)

    def show_values(self, values: ValueState | None) -> None:
        self._stop_reading()
        self._values = values
        self.setVisible(values is not None)
        if values is None:
            return
        self.today.setData(values.spots, values.today)
        self.at_expiry.setData(values.spots, values.at_expiry)
        self.current.setData([values.spot], [values.price])

        top = max(*values.today, *values.at_expiry)
        shade = QLinearGradient(0, 0, 0, top)  # from the bottom to the top of the chart
        for stop, color, opacity in ((0, SURFACE_RAMP[0], 0.15), (1, SURFACE_RAMP[3], 0.5)):
            faded = QColor(color)
            faded.setAlphaF(opacity)
            shade.setColorAt(stop, faded)
        self._between.setBrush(QBrush(shade))

        gains = values.at_expiry[-1] > values.at_expiry[0]  # from a rise, as a call does
        self._write(self._price, values.spot, values.price, left=gains)
        self._price.setText(f"{values.price:,.2f}")
        curves = (values.today, values.at_expiry)
        low, high = values.spots[0], values.spots[-1]
        for name, curve, share in zip(self._names, curves, _NAMES_AT, strict=True):
            x = low + (high - low) * (share if gains else 1 - share)
            # The first name goes above its curve and the second below, on the empty sides.
            above = curve is values.today
            self._write(name, x, self._at(x, curve), left=gains == above, above=above)

        box = self.getPlotItem().vb
        box.setXRange(low, high, padding=0.02)
        box.setYRange(0, top or 1, padding=0.06)

    @staticmethod
    def _write(text: pg.TextItem, x: float, y: float, *, left: bool, above: bool = True) -> None:
        text.setAnchor((1.1 if left else -0.1, 1.1 if above else -0.1))
        text.setPos(x, y)

    def _at(self, spot: float, curve: tuple[float, ...]) -> float:
        assert self._values is not None
        return float(np.interp(spot, self._values.spots, curve))

    def _read(self, x: float) -> None:
        values = self._values
        if values is None:
            return
        spot = min(max(x, values.spots[0]), values.spots[-1])
        today, later = self._at(spot, values.today), self._at(spot, values.at_expiry)
        self._crosshair.setValue(spot)
        self._crosshair.setVisible(True)
        self._read_points.setData([spot, spot], [today, later], brush=[CHOSEN, ACCENT])
        self.readout.show_at(
            self._on_screen(spot, max(today, later)),
            f"{today:,.2f} today",
            f"{later:,.2f} at expiry",
            f"Stock at {spot:,.2f}",
        )

    def _stop_reading(self) -> None:
        super()._stop_reading()
        self._crosshair.setVisible(False)
        self._read_points.setData([], [])
