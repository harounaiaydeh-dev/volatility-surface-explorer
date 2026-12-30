"""Charts that show why an arbitrage finding is a problem."""

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt

from vol_surface.interface_adapters.check_arbitrage.state import MoveChart, Point, PriceChart
from vol_surface.view.hover_plot import HoverPlot
from vol_surface.view.style import BACKGROUND, BUY, MUTED, SELL, TEXT

_NEIGHBOURS = 3  # strikes to show on either side of those in the trade


def _marker(color: str) -> pg.ScatterPlotItem:
    return pg.ScatterPlotItem(size=13, brush=color, pen=pg.mkPen(BACKGROUND, width=2))


def _label(color: str, anchor: tuple[float, float]) -> pg.TextItem:
    """`anchor` is the part of the text placed on its position: (0.5, 1) is its bottom centre."""
    return pg.TextItem(color=color, anchor=anchor)


class PricePlot(HoverPlot):
    """Prices by strike. A dashed line shows the most that the option to sell should fetch."""

    def __init__(self) -> None:
        super().__init__("Strike", "Price")
        self._chart: PriceChart | None = None
        self._line = pg.PlotDataItem(
            pen=pg.mkPen(MUTED, width=1),
            symbol="o",
            symbolSize=6,
            symbolBrush=MUTED,
            symbolPen=None,
        )
        self._spreads = pg.ErrorBarItem(
            x=np.zeros(1), y=np.zeros(1), height=np.zeros(1), pen=pg.mkPen(MUTED, width=1)
        )
        self.limit = pg.PlotDataItem(pen=pg.mkPen(BUY, width=2, style=Qt.PenStyle.DashLine))
        self.excess = pg.PlotDataItem(pen=pg.mkPen(SELL, width=4))
        self.buys, self.sell = _marker(BUY), _marker(SELL)
        self._sell_label = _label(SELL, (0.5, 1.4))
        self._buy_labels = [_label(BUY, (0.5, -0.4)) for _ in range(2)]
        for item in (
            self._line,
            self._spreads,
            self.limit,
            self.excess,
            self.buys,
            self.sell,
            self._sell_label,
            *self._buy_labels,
        ):
            self.getPlotItem().addItem(item)

    def show_prices(self, chart: PriceChart) -> None:
        self._stop_reading()
        self._chart = chart
        strikes, bids, asks = map(np.array, (chart.strikes, chart.bids, chart.asks))
        middles = (bids + asks) / 2
        self._line.setData(strikes, middles)
        self._spreads.setData(x=strikes, y=middles, height=asks - bids)

        strike, bid = chart.sell
        self.limit.setData(*zip(*sorted([*chart.buys, (strike, chart.limit)]), strict=True))
        self.excess.setData([strike, strike], [chart.limit, bid])
        self.sell.setData([strike], [bid])
        self.buys.setData(*zip(*chart.buys, strict=True))
        self._sell_label.setText(f"Sell, {bid - chart.limit:,.2f} too high")
        self._sell_label.setPos(strike, bid)
        for label, buy in zip(self._buy_labels, (*chart.buys, None), strict=False):
            label.setVisible(buy is not None)
            if buy is not None:
                label.setText("Buy")
                label.setPos(*buy)
        self._zoom(chart)

    def _zoom(self, chart: PriceChart) -> None:
        """Show only the strikes around the trade, or the gap can be too small to see."""
        strikes, bids, asks = map(np.array, (chart.strikes, chart.bids, chart.asks))
        used = [strike for strike, _ in (*chart.buys, chart.sell)]
        first = max(int(np.searchsorted(strikes, min(used))) - _NEIGHBOURS, 0)
        last = min(int(np.searchsorted(strikes, max(used))) + _NEIGHBOURS, len(strikes) - 1)
        low = min(float(bids[first : last + 1].min()), chart.limit)
        high = max(float(asks[first : last + 1].max()), chart.limit)
        box = self.getPlotItem().vb
        box.setXRange(float(strikes[first]), float(strikes[last]), padding=0.08)
        box.setYRange(low, high, padding=0.15)  # room for the labels

    def _read(self, x: float) -> None:
        if self._chart is None:
            return
        strikes = np.array(self._chart.strikes)
        index = int(np.argmin(np.abs(strikes - x)))
        bid, ask = self._chart.bids[index], self._chart.asks[index]
        self.readout.show_at(
            self._on_screen(float(strikes[index]), ask),
            f"Strike {strikes[index]:,.2f}",
            f"{bid:,.2f} bid, {ask:,.2f} ask",
        )


class MovePlot(HoverPlot):
    """The move that options expect by each expiry, with the stretch where it falls."""

    def __init__(self) -> None:
        super().__init__("Years to expiry", "Expected move (%)")
        self._chart: MoveChart | None = None
        self._line = pg.PlotDataItem(pen=pg.mkPen(MUTED, width=2), antialias=True)
        self.limit = pg.PlotDataItem(pen=pg.mkPen(BUY, width=2, style=Qt.PenStyle.DashLine))
        self.near, self.far = _marker(BUY), _marker(SELL)
        self._near_label = _label(BUY, (0.5, 1.4))
        self._far_label = _label(SELL, (0.5, -0.4))
        self._cursor = pg.ScatterPlotItem(size=9, brush=TEXT, pen=pg.mkPen(BACKGROUND, width=2))
        for item in (
            self._line,
            self.limit,
            self.near,
            self.far,
            self._near_label,
            self._far_label,
            self._cursor,
        ):
            self.getPlotItem().addItem(item)

    def show_moves(self, chart: MoveChart) -> None:
        self._stop_reading()
        self._chart = chart
        self._line.setData(chart.years, chart.moves)
        self.limit.setData([chart.near[0], chart.far[0]], [chart.near[1], chart.near[1]])
        for marker, label, text, point in (
            (self.near, self._near_label, "Already this much", chart.near),
            (self.far, self._far_label, "Less by here", chart.far),
        ):
            marker.setData(*([value] for value in point))
            label.setText(text)
            label.setPos(*point)
        box = self.getPlotItem().vb
        box.setXRange(0, max(chart.years), padding=0.05)
        box.setYRange(0, max(chart.moves), padding=0.12)

    def _read(self, x: float) -> None:
        if self._chart is None:
            return
        points: list[Point] = list(zip(self._chart.years, self._chart.moves, strict=True))
        years, move = min(points, key=lambda point: abs(point[0] - x))
        self._cursor.setData([years], [move])
        self.readout.show_at(
            self._on_screen(years, move), f"{move:.1f}% move", f"{years:.2f} years to expiry"
        )

    def _stop_reading(self) -> None:
        super()._stop_reading()
        self._cursor.setData([], [])
