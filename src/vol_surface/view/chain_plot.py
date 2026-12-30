"""A chart of how much one expiry's calls and puts are traded or held."""

from collections.abc import Callable, Sequence

import numpy as np
import pyqtgraph as pg

from vol_surface.interface_adapters.load_chain.state import QuoteState, StrikeState
from vol_surface.view.strike_plot import StrikePlot
from vol_surface.view.style import CALLS, FIELD, MUTED, PUTS

_BAR_SHARE = 0.7  # of the distance between two strikes
_THINNEST_BAR = 0.003  # of the chart's width, so that a bar never gets too thin to see


class _CountAxis(pg.AxisItem):  # type: ignore[misc]
    """Puts are drawn below zero, but there are not minus 500 of them."""

    def __init__(self) -> None:
        super().__init__("left")
        self.enableAutoSIPrefix(False)

    def tickStrings(self, values: Sequence[float], scale: float, spacing: float) -> list[str]:
        return [f"{abs(value):,.0f}" if float(value).is_integer() else "" for value in values]


class ChainPlot(StrikePlot):
    """Calls go up and puts go down from each strike. Hover anywhere to read the nearest one."""

    def __init__(self) -> None:
        super().__init__("Contracts", _CountAxis())
        self._strikes: tuple[StrikeState, ...] = ()
        self._bar_width = 1.0
        self.calls = pg.BarGraphItem(x=[], height=[], width=1, brush=CALLS, pen=None)
        self.puts = pg.BarGraphItem(x=[], height=[], width=1, brush=PUTS, pen=None)
        self._highlight = pg.LinearRegionItem(movable=False, brush=FIELD, pen=pg.mkPen(None))
        self._highlight.setZValue(-20)  # behind the bars and the grid
        zero = pg.InfiniteLine(pos=0, angle=0, pen=pg.mkPen(MUTED, width=1))
        self.spot.setZValue(10)  # in front of the bars
        for item in (self._highlight, self.calls, self.puts, zero):
            self.getPlotItem().addItem(item)
        self.clear_strikes()

    def show_strikes(
        self,
        strikes: tuple[StrikeState, ...],
        spot: float,
        measure: str,
        count: Callable[[QuoteState], int],
    ) -> None:
        """`count` picks the figure that `measure` names. `strikes` must not be empty."""
        self._stop_reading()
        self._strikes = strikes
        self.getPlotItem().setLabel("left", measure, color=MUTED)
        positions = np.array([strike.strike for strike in strikes])
        calls = np.array([count(strike.call) if strike.call else 0 for strike in strikes])
        puts = np.array([count(strike.put) if strike.put else 0 for strike in strikes])

        gap = float(np.min(np.diff(positions))) if len(positions) > 1 else 1.0
        left, right = min(positions[0], spot) - gap, max(positions[-1], spot) + gap
        self._bar_width = max(_BAR_SHARE * gap, _THINNEST_BAR * (right - left))
        self.calls.setOpts(x=positions, height=calls, width=self._bar_width)
        self.puts.setOpts(x=positions, height=-puts, width=self._bar_width)
        self._show_spot(spot)

        highest = max(int(calls.max()), int(puts.max()), 1)
        box = self.getPlotItem().vb
        box.setXRange(left, right, padding=0)
        # Always some room for the side with less, and for the word "Spot" above the bars.
        lowest, top = max(puts.max(), highest / 10), max(calls.max(), highest / 10)
        box.setYRange(-1.05 * lowest, top + 0.12 * (top + lowest), padding=0)

    def clear_strikes(self) -> None:
        self._stop_reading()
        self._strikes = ()
        for bars in (self.calls, self.puts):
            bars.setOpts(x=[], height=[])
        self._show_spot(None)

    def _read(self, strike: float) -> None:
        if not self._strikes:
            return
        index = min(range(len(self._strikes)), key=lambda i: abs(self._strikes[i].strike - strike))
        nearest = self._strikes[index]
        reach = self._bar_width / _BAR_SHARE / 2
        self._highlight.setRegion((nearest.strike - reach, nearest.strike + reach))
        self._highlight.setVisible(True)
        top = self._on_screen(nearest.strike, self.calls.opts["height"][index])
        self.readout.show_at(
            top,
            f"Strike {nearest.strike:,.2f}",
            nearest.call.summary if nearest.call else "Call: no reliable quote",
            nearest.put.summary if nearest.put else "Put: no reliable quote",
            clear=self._on_screen(nearest.strike + reach, 0).x() - top.x(),
        )

    def _stop_reading(self) -> None:
        super()._stop_reading()
        self._highlight.setVisible(False)
