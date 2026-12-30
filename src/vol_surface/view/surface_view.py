"""The volatility surface screen: the 3D surface beside 2D charts of its expiries."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
)

from vol_surface.interface_adapters.build_surface.controller import BuildSurfaceController
from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState, SmileState
from vol_surface.interface_adapters.explain_screen.screens import describe_surface
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.expiry_picker import ExpiryPicker
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.outlook_plots import RangePlot, TermPlot
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.smile_plot import SmilePlot
from vol_surface.view.style import CHOSEN, COMPARED, MUTED_STYLE
from vol_surface.view.surface_plot import SurfacePlot
from vol_surface.view.ticker_bar import TickerBar

_NO_COMPARISON = "Compare"
_DATE_WIDTH = 136  # pixels, enough for a date and the arrow beside it


class SurfaceView(ExplainableScreen):
    # Moves state from the worker's thread to the UI thread, as in ChainView.
    _state_changed = Signal(object)

    def __init__(
        self,
        controller: BuildSurfaceController,
        view_model: ViewModel[BuildSurfaceState],
        ticker: SharedTicker,
    ) -> None:
        super().__init__()
        self._state = view_model.state
        # Not part of the layout, because the window shows it at the top.
        self.bar = TickerBar(controller.build, ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.header = ResultHeader("Enter a ticker to see its volatility surface.")
        self.bar.started.connect(self.header.start_loading)
        self.bar.finished.connect(self.header.stop_loading)

        self.surface = SurfacePlot()
        self.expiry = ExpiryPicker()
        self.expiry.currentIndexChanged.connect(self._refresh)
        self.compared = ExpiryPicker()
        self.compared.currentIndexChanged.connect(self._refresh)
        self.shown = SegmentedControl(
            [("Smile", "smile"), ("By expiry", "term"), ("Price range", "range")]
        )
        self.shown.changed.connect(self._refresh)
        self.smile, self.term, self.range = SmilePlot(), TermPlot(), RangePlot()
        self._pages = QStackedWidget()
        for page in (self.smile, self.term, self.range):
            self._pages.addWidget(page)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet(MUTED_STYLE)

        self.charts = QSplitter(Qt.Orientation.Horizontal)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(MUTED_STYLE)
        surface_card = Card("Surface")
        surface_card.body.addWidget(self.surface, 1)
        surface_card.body.addWidget(self.hint)
        expiry_card = Card("Expiry")
        expiry_card.body.addWidget(self.shown)
        expiries = QHBoxLayout()
        expiries.setSpacing(8)
        for picker in (self.expiry, self.compared):
            picker.setMinimumWidth(_DATE_WIDTH)
            expiries.addWidget(picker, 1)
        expiry_card.body.addLayout(expiries)
        expiry_card.body.addWidget(self._pages, 1)
        expiry_card.body.addWidget(self.caption)
        self.charts.addWidget(surface_card)
        self.charts.addWidget(expiry_card)
        self.charts.setHandleWidth(48)
        self.charts.setSizes([640, 440])

        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.addWidget(self.header)
        layout.addWidget(self.charts, 1)
        layout.addStretch(0)

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _show_unexpected_error(self) -> None:
        self._show(
            BuildSurfaceState(error="Something went wrong while building the surface. Try again.")
        )

    def _show(self, state: BuildSurfaceState) -> None:
        self._state = state
        self.header.show_result(state.error, state.notice, state.facts, state.detail)

        self.charts.setVisible(state.surface is not None)
        if state.surface is None:
            self.surface.clear_surface()
        else:
            self.surface.show_surface(state.surface)
        for plot in (self.term, self.range):
            plot.show_outlooks(state.smiles, state.spot)
        labels = [smile.label for smile in state.smiles]
        self.expiry.show_expiries(labels, [len(smile.strikes) for smile in state.smiles])
        # Counted as the largest, so that nothing is compared until the user asks for it.
        self.compared.show_expiries([_NO_COMPARISON, *labels], [1] + [0] * len(labels))

    def context(self) -> ScreenContext:
        smile, compared = self._chosen()
        return describe_surface(self._state, smile, self.shown.value, compared)

    def _chosen(self) -> tuple[SmileState | None, SmileState | None]:
        """The chosen expiry, and the one to compare it with."""
        index = self.expiry.currentIndex()
        if index < 0:  # the list of expiries was emptied
            return None, None
        smiles = self._state.smiles
        other = self.compared.currentIndex() - 1  # the first entry stands for no comparison
        compare = self.shown.value == "smile" and other >= 0 and other != index
        return smiles[index], smiles[other] if compare else None

    def _refresh(self) -> None:
        """Show what the lists and buttons above the charts ask for."""
        self.context_changed.emit()
        shown = self.shown.value
        self.compared.setVisible(shown == "smile")
        self._pages.setCurrentWidget(
            {"smile": self.smile, "term": self.term, "range": self.range}[shown]
        )
        smile, compared = self._chosen()
        if smile is None:
            self.smile.clear_smile()
            return

        self.smile.show_smile(smile, self._state.spot, compared)
        self.surface.show_smile(smile, compared)
        self.term.choose(smile)
        self.range.choose(smile)
        self.hint.setText(
            "Drag to rotate, scroll to zoom, double-click to reset. "
            f'<span style="color: {CHOSEN}">White line</span>: the chosen expiry.'
            + (f' <span style="color: {COMPARED}">Blue line</span>: the other.' if compared else "")
        )
        if shown == "term":
            self.caption.setText(smile.volatility_text)
        elif shown == "range":
            self.caption.setText(smile.range_text)
        elif compared is not None:
            self.caption.setText(
                f'<span style="color: {CHOSEN}">\N{BLACK CIRCLE}</span> {smile.label} &nbsp; '
                f'<span style="color: {COMPARED}">\N{BLACK SQUARE}</span> {compared.label}'
            )
        else:
            self.caption.setText("Each point is one strike. Where it is higher, options cost more.")
