"""The options chain screen: the quotes that passed the filters, as a chart or as a table."""

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.explain_screen.screens import describe_chain
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.state import (
    COLUMNS,
    BalanceState,
    ExpiryState,
    LoadChainState,
    QuoteState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.chain_plot import ChainPlot
from vol_surface.view.date_line import DateLine
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.sketches import draw_bars
from vol_surface.view.start_page import StartPage
from vol_surface.view.style import CALLS, MUTED_STYLE, PUTS
from vol_surface.view.text_table import TextTable
from vol_surface.view.ticker_bar import TickerBar

NUMBER_COLUMNS = {"Strike", "Bid", "Ask", "Volume", "Open interest"}


@dataclass(frozen=True, slots=True)
class Measure:
    """Something the bars can stand for."""

    count: Callable[[QuoteState], int]
    balance: Callable[[ExpiryState], BalanceState]
    done: str  # as in "50 calls traded"


MEASURES = {
    "volume": Measure(lambda quote: quote.volume, lambda expiry: expiry.volume, "traded"),
    "open interest": Measure(
        lambda quote: quote.open_interest, lambda expiry: expiry.open_interest, "still open"
    ),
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

        self.header = ResultHeader()
        self.bar.started.connect(self.header.start_loading)
        self.bar.finished.connect(self.header.stop_loading)
        self.start = StartPage(
            "See where the trading is",
            "Every call and put on a stock, by strike and expiry date. "
            "The longest bars show the prices that most traders care about.",
            draw_bars,
            self.bar,
        )

        self._state = view_model.state
        self.title = QLabel()
        self.title.setObjectName("finding")
        self.title.setWordWrap(True)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet(MUTED_STYLE)
        self.measure = SegmentedControl([("Volume", "volume"), ("Open interest", "open interest")])
        self.measure.changed.connect(self._draw)
        self.show_table = QPushButton("Show table")
        self.show_table.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # a click needs no focus ring
        self.show_table.clicked.connect(self._switch)
        self.chart = ChainPlot()
        self.table = TextTable(COLUMNS, numbers=NUMBER_COLUMNS)
        self._pages = QStackedWidget()
        self._pages.addWidget(self.chart)
        self._pages.addWidget(self.table)
        self.dates = DateLine()
        self.dates.changed.connect(self._choose)

        self.results = QWidget()
        results = QVBoxLayout(self.results)
        results.setContentsMargins(0, 8, 0, 0)
        results.setSpacing(16)
        results.addLayout(self._heading())
        results.addWidget(self._pages, 1)
        results.addWidget(self.dates)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.addWidget(self.header)
        layout.addWidget(self.start, 1)
        layout.addWidget(self.results, 1)
        layout.addStretch(0)  # keeps the rest at the top while the results are hidden

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _heading(self) -> QHBoxLayout:
        """What stands out, beside the buttons that change what is shown."""
        texts = QVBoxLayout()
        texts.setSpacing(6)
        texts.addWidget(self.title)
        texts.addWidget(self.caption)
        heading = QHBoxLayout()
        heading.setSpacing(8)
        heading.addLayout(texts, 1)
        heading.addSpacing(24)
        for button in (self.measure, self.show_table):
            heading.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        heading.insertSpacing(heading.count() - 1, 16)  # it does something else than the others
        return heading

    def context(self) -> ScreenContext:
        return describe_chain(self._state, self._chosen(), self.measure.value)

    def _chosen(self) -> ExpiryState | None:
        expiries, index = self._state.expiries, self.dates.index
        # The dates can still be those of the previous chain.
        return expiries[index] if 0 <= index < len(expiries) else None

    def _switch(self) -> None:
        to_table = self._pages.currentWidget() is self.chart
        self._pages.setCurrentWidget(self.table if to_table else self.chart)
        self.show_table.setText("Show chart" if to_table else "Show table")

    def _show_unexpected_error(self) -> None:
        self._show(LoadChainState(error="Something went wrong while loading. Try again."))

    def _show(self, state: LoadChainState) -> None:
        self._state = state
        self.start.setVisible(not state.facts)
        self.header.show_result(state.error, state.notice, state.facts, state.detail)
        self.results.setVisible(bool(state.expiries))
        self.dates.show_dates(
            [expiry.label for expiry in state.expiries],
            [expiry.years for expiry in state.expiries],
            [len(expiry.strikes) for expiry in state.expiries],
        )

    def _choose(self) -> None:
        """Show the quotes of the chosen date."""
        expiry = self._chosen()
        self.table.show_rows(expiry.rows if expiry else ())
        self._draw()

    def _draw(self) -> None:
        """Show the chosen date and measure on the chart."""
        self.context_changed.emit()
        expiry = self._chosen()
        if expiry is None:
            self.chart.clear_strikes()
            return
        measure = MEASURES[self.measure.value]
        self.chart.show_strikes(expiry.strikes, self._state.spot, measure.count)
        balance = measure.balance(expiry)
        self.title.setText(balance.title)
        self.chart.setAccessibleDescription(balance.title)
        self.caption.setText(
            f'<b style="color: {CALLS}">{_counted(balance.calls, "call")}</b> and '
            f'<b style="color: {PUTS}">{_counted(balance.puts, "put")}</b> '
            f"{measure.done} for {expiry.label}, among the quotes kept"
        )


def _counted(count: int, name: str) -> str:
    return f"{count:,} {name}{'' if count == 1 else 's'}"
