"""The options chain screen: the quotes that passed the filters, as a chart or as a table."""

from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from vol_surface.interface_adapters.explain_screen.screens import describe_chain
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.state import COLUMNS, LoadChainState, QuoteState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.chain_plot import ChainPlot
from vol_surface.view.expiry_picker import ExpiryPicker
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.style import CALLS, MUTED_STYLE, PUTS
from vol_surface.view.text_table import TextTable
from vol_surface.view.ticker_bar import TickerBar

NUMBER_COLUMNS = {"Strike", "Bid", "Ask", "Volume", "Open interest"}

# What the bars can show: the axis label, and where to find the figure.
MEASURES: dict[str, tuple[str, Callable[[QuoteState], int]]] = {
    "volume": ("Contracts traded", lambda quote: quote.volume),
    "open interest": ("Contracts still open", lambda quote: quote.open_interest),
}


class ChainView(ExplainableScreen):
    # The view model is updated on the worker's thread. Passing its state through
    # a signal moves it to the UI thread, the only one allowed to touch widgets.
    _state_changed = Signal(object)

    def __init__(
        self,
        controller: LoadChainController,
        view_model: ViewModel[LoadChainState],
        ticker: SharedTicker,
    ) -> None:
        super().__init__()
        # Not part of the layout, because the window shows it at the top.
        self.bar = TickerBar(controller.load, ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.header = ResultHeader("Enter a ticker to see its options.")
        self.bar.started.connect(self.header.start_loading)
        self.bar.finished.connect(self.header.stop_loading)

        self._state = view_model.state
        self.shown_as = SegmentedControl([("Chart", "chart"), ("Table", "table")])
        self.shown_as.changed.connect(self._switch)
        self.expiry = ExpiryPicker()
        self.expiry.currentIndexChanged.connect(self._draw)
        self.measure = SegmentedControl([("Volume", "volume"), ("Open interest", "open interest")])
        self.measure.changed.connect(self._draw)
        self.chart = ChainPlot()
        self.legend = QLabel()
        self.table = TextTable(COLUMNS, numbers=NUMBER_COLUMNS)

        self.results = QWidget()
        results = QVBoxLayout(self.results)
        results.setContentsMargins(0, 0, 0, 0)
        results.setSpacing(12)
        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_chart_card())
        self._pages.addWidget(self.table)
        switch = QHBoxLayout()
        switch.addWidget(self.shown_as)
        switch.addStretch(1)  # keeps the buttons small
        results.addLayout(switch)
        results.addWidget(self._pages, 1)

        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.addWidget(self.header)
        layout.addWidget(self.results, 1)
        layout.addStretch(0)  # keeps the rest at the top while the results are hidden

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _build_chart_card(self) -> QWidget:
        card = Card("Calls and puts by strike")
        controls = QHBoxLayout()
        controls.setSpacing(12)
        self.expiry.setMinimumWidth(150)
        controls.addWidget(self.expiry)
        controls.addWidget(self.measure)
        controls.addStretch(1)
        controls.addWidget(self.legend)
        hint = QLabel("Hover over a strike to see its prices. Removed quotes are not counted.")
        hint.setStyleSheet(MUTED_STYLE)
        card.body.addLayout(controls)
        card.body.addWidget(self.chart, 1)
        card.body.addWidget(hint)
        return card

    def context(self) -> ScreenContext:
        index = self.expiry.currentIndex()
        expiry = self._state.expiries[index] if index >= 0 else None
        return describe_chain(self._state, expiry, self.measure.value)

    def _switch(self) -> None:
        self._pages.setCurrentIndex(0 if self.shown_as.value == "chart" else 1)

    def _show_unexpected_error(self) -> None:
        self._show(LoadChainState(error="Something went wrong while loading. Try again."))

    def _show(self, state: LoadChainState) -> None:
        self._state = state
        self.header.show_result(state.error, state.notice, state.facts, state.detail)
        self.table.show_rows(state.rows)
        self.expiry.show_expiries(
            [expiry.label for expiry in state.expiries],
            [len(expiry.strikes) for expiry in state.expiries],
        )
        self.results.setVisible(bool(state.rows))

    def _draw(self) -> None:
        """Show the chosen expiry and measure on the chart."""
        self.context_changed.emit()
        index = self.expiry.currentIndex()
        if index < 0:  # there are no expiries
            self.chart.clear_strikes()
            self.legend.clear()
            return
        strikes = self._state.expiries[index].strikes
        label, count = MEASURES[self.measure.value]
        self.chart.show_strikes(strikes, self._state.spot, label, count)
        calls = sum(count(strike.call) for strike in strikes if strike.call)
        puts = sum(count(strike.put) for strike in strikes if strike.put)
        self.legend.setText(
            f'<span style="color: {CALLS}">\N{BLACK SQUARE}</span> Calls {calls:,}'
            "&nbsp;&nbsp;&nbsp;&nbsp;"
            f'<span style="color: {PUTS}">\N{BLACK SQUARE}</span> Puts {puts:,}'
        )
