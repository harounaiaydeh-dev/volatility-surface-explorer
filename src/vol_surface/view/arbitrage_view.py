"""The arbitrage screen: prices that contradict each other, as charts or as a table."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.check_arbitrage.controller import CheckArbitrageController
from vol_surface.interface_adapters.check_arbitrage.state import (
    COLUMNS,
    CheckArbitrageState,
    PriceChart,
)
from vol_surface.interface_adapters.explain_screen.screens import describe_arbitrage
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.finding_plots import MovePlot, PricePlot
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.text_table import TextTable
from vol_surface.view.ticker_bar import TickerBar
from vol_surface.view.wrapped_list import WrappedList

FITTED_COLUMNS = ("Expiry", "Details", "Profit per share")  # the other one gets what is left


class ArbitrageView(ExplainableScreen):
    # Moves state from the worker's thread to the UI thread, as in ChainView.
    _state_changed = Signal(object)

    def __init__(
        self,
        controller: CheckArbitrageController,
        view_model: ViewModel[CheckArbitrageState],
        ticker: SharedTicker,
    ) -> None:
        super().__init__()
        # Not part of the layout, because the window shows it at the top.
        self.bar = TickerBar(controller.check, ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.header = ResultHeader("Enter a ticker to check its prices for arbitrage.")
        self.bar.started.connect(self.header.start_loading)
        self.bar.finished.connect(self.header.stop_loading)
        self._state = view_model.state
        self.findings = WrappedList()
        self.findings.currentRowChanged.connect(self._explain)
        self.price_plot, self.move_plot = PricePlot(), MovePlot()
        self.explanation = QLabel()
        self.explanation.setWordWrap(True)
        self.table = TextTable(COLUMNS, numbers={"Profit per share"})
        for name in FITTED_COLUMNS:
            self.table.horizontalHeader().setSectionResizeMode(
                COLUMNS.index(name), QHeaderView.ResizeMode.ResizeToContents
            )

        self.shown_as = SegmentedControl([("Chart", "chart"), ("Table", "table")])
        self.shown_as.changed.connect(self._switch)
        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_charts())
        self._pages.addWidget(self.table)
        self.results = QWidget()
        results = QVBoxLayout(self.results)
        results.setContentsMargins(0, 0, 0, 0)
        results.setSpacing(12)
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

    def _build_charts(self) -> QWidget:
        problems = Card("Problems")
        problems.body.addWidget(self.findings, 1)
        reason = Card("What is wrong")
        self._plots = QStackedWidget()
        self._plots.setStyleSheet("QStackedWidget { background: transparent; }")
        self._plots.addWidget(self.price_plot)
        self._plots.addWidget(self.move_plot)
        reason.body.addWidget(self._plots, 1)
        reason.body.addWidget(self.explanation)
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(48)
        row.addWidget(problems, 1)
        row.addWidget(reason, 2)
        return page

    def context(self) -> ScreenContext:
        chosen = self.findings.currentRow()
        return describe_arbitrage(self._state, chosen if chosen >= 0 else None)

    def _switch(self) -> None:
        self._pages.setCurrentIndex(0 if self.shown_as.value == "chart" else 1)

    def _explain(self, index: int) -> None:
        self.context_changed.emit()
        if index < 0:  # the list was emptied
            return
        finding = self._state.findings[index]
        self.explanation.setText(finding.explanation)
        if isinstance(finding.chart, PriceChart):
            self.price_plot.show_prices(finding.chart)
            self._plots.setCurrentWidget(self.price_plot)
        else:
            self.move_plot.show_moves(finding.chart)
            self._plots.setCurrentWidget(self.move_plot)

    def _show_unexpected_error(self) -> None:
        self._show(CheckArbitrageState(error="Something went wrong while checking. Try again."))

    def _show(self, state: CheckArbitrageState) -> None:
        self._state = state
        self.header.show_result(state.error, state.notice, state.facts, state.detail)
        self.table.show_rows(state.rows)
        self.findings.clear()
        self.findings.addItems(
            [f"{finding.title}\n{finding.summary}" for finding in state.findings]
        )
        self.findings.setCurrentRow(0)
        self.results.setVisible(bool(state.findings))
        self.context_changed.emit()  # even if there were no findings before or after
