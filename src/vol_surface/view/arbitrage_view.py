"""The arbitrage screen: prices that contradict each other, on a chart or in a table."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.check_arbitrage.controller import CheckArbitrageController
from vol_surface.interface_adapters.check_arbitrage.state import (
    COLUMNS,
    CheckArbitrageState,
)
from vol_surface.interface_adapters.explain_screen.screens import describe_arbitrage
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.finding_list import FindingList
from vol_surface.view.finding_plot import FindingPlot
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.sketches import draw_misfit
from vol_surface.view.start_page import StartPage
from vol_surface.view.style import MUTED_STYLE, show_text
from vol_surface.view.text_table import TextTable
from vol_surface.view.ticker_bar import TickerBar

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

        self.header = ResultHeader()
        self.bar.started.connect(self.header.start_loading)
        self.bar.finished.connect(self.header.stop_loading)
        self.start = StartPage(
            "Find prices that contradict each other",
            "When two option prices cannot both be right, this "
            "shows which one is out of line, and by how much.",
            draw_misfit,
            self.bar,
        )
        self._state = view_model.state
        self.title = QLabel()
        self.title.setObjectName("finding")
        self.title.setWordWrap(True)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet(MUTED_STYLE)
        self.show_table = QPushButton("Show table")
        self.show_table.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # a click needs no focus ring
        self.show_table.clicked.connect(self._switch)
        self.findings = FindingList()
        self.findings.currentRowChanged.connect(self._explain)
        self.chart = FindingPlot()
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.table = TextTable(COLUMNS, numbers={"Profit per share"})
        for name in FITTED_COLUMNS:
            self.table.horizontalHeader().setSectionResizeMode(
                COLUMNS.index(name), QHeaderView.ResizeMode.ResizeToContents
            )
        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_charts())
        self._pages.addWidget(self.table)

        self.results = QWidget()
        results = QVBoxLayout(self.results)
        results.setContentsMargins(0, 8, 0, 0)
        results.setSpacing(6)
        heading = QHBoxLayout()
        heading.setSpacing(24)
        heading.addWidget(self.title, 1)
        heading.addWidget(self.show_table, 0, Qt.AlignmentFlag.AlignTop)
        results.addLayout(heading)
        results.addWidget(self.caption)
        results.addSpacing(12)
        results.addWidget(self._pages, 1)
        results.addStretch(0)  # keeps the rest at the top while there are no problems

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.addWidget(self.header)
        layout.addWidget(self.start, 1)
        layout.addWidget(self.results, 1)
        layout.addStretch(0)  # keeps the rest at the top while the results are hidden

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _build_charts(self) -> QWidget:
        """The problems to choose from, and beside them what is wrong with the chosen one."""
        reason = QVBoxLayout()
        reason.setSpacing(12)
        reason.addWidget(self.chart, 1)
        reason.addWidget(self.note)
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(48)
        row.addWidget(self.findings, 3)
        row.addLayout(reason, 7)
        return page

    def context(self) -> ScreenContext:
        chosen = self.findings.currentRow()
        return describe_arbitrage(self._state, chosen if chosen >= 0 else None)

    def _switch(self) -> None:
        to_table = self._pages.currentWidget() is not self.table
        self._pages.setCurrentIndex(1 if to_table else 0)
        self.show_table.setText("Show chart" if to_table else "Show table")

    def _explain(self, index: int) -> None:
        self.context_changed.emit()
        if index < 0:  # the list was emptied
            return
        finding = self._state.findings[index]
        self.chart.show_finding(finding.chart)
        self.note.setText(finding.note)

    def _show_unexpected_error(self) -> None:
        self._show(CheckArbitrageState(error="Something went wrong while checking. Try again."))

    def _show(self, state: CheckArbitrageState) -> None:
        self._state = state
        self.start.setVisible(not state.facts)
        self.header.show_result(state.error, state.notice, state.facts, "")
        self.title.setText(state.title)
        show_text(self.caption, state.detail)
        self.table.show_rows(state.rows)
        self.findings.show_findings(state.findings)
        self._pages.setVisible(bool(state.findings))
        self.show_table.setVisible(bool(state.findings))
        self.results.setVisible(bool(state.title))
        self.context_changed.emit()  # even if there were no findings before or after
