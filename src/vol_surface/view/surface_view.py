"""The volatility surface screen: the 3D surface beside 2D charts of its expiries."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from vol_surface.interface_adapters.build_surface.controller import BuildSurfaceController
from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState, SmileState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.expiry_picker import ExpiryPicker
from vol_surface.view.outlook_plots import RangePlot, TermPlot
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.smile_plot import SmilePlot
from vol_surface.view.style import MUTED_STYLE, SMILE
from vol_surface.view.surface_plot import SurfacePlot
from vol_surface.view.ticker_bar import TickerBar


class SurfaceView(QWidget):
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
        self.bar = TickerBar(controller.build, ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.header = ResultHeader("Enter a ticker to see its volatility surface.")
        self.bar.started.connect(self.header.hide_hint)

        self.surface = SurfacePlot()
        self.expiry = ExpiryPicker()
        self.expiry.currentIndexChanged.connect(self._choose_expiry)
        self.shown = SegmentedControl(
            [("Smile", "smile"), ("By expiry", "term"), ("Price range", "range")]
        )
        self.shown.changed.connect(self._switch)
        self.smile, self.term, self.range = SmilePlot(), TermPlot(), RangePlot()
        self._pages = QStackedWidget()
        for page in (self.smile, self.term, self.range):
            self._pages.addWidget(page)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet(MUTED_STYLE)

        self.charts = QSplitter(Qt.Orientation.Horizontal)
        hint = QLabel(
            "Drag to rotate, scroll to zoom, double-click to reset. "
            f'<span style="color: {SMILE}">Orange line</span>: the chosen expiry.'
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(MUTED_STYLE)
        surface_card = Card("Surface")
        surface_card.body.addWidget(self.surface, 1)
        surface_card.body.addWidget(hint)
        expiry_card = Card("Expiry")
        expiry_card.body.addWidget(self.expiry)
        expiry_card.body.addWidget(self.shown)
        expiry_card.body.addWidget(self._pages, 1)
        expiry_card.body.addWidget(self.caption)
        self.charts.addWidget(surface_card)
        self.charts.addWidget(expiry_card)
        self.charts.setHandleWidth(12)
        self.charts.setSizes([640, 440])

        layout = QVBoxLayout(self)
        layout.addWidget(self.bar)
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
        self.expiry.show_expiries(
            [smile.label for smile in state.smiles], [len(smile.strikes) for smile in state.smiles]
        )

    def _choose_expiry(self, index: int) -> None:
        if index < 0:  # the list of expiries was emptied
            self.smile.clear_smile()
            return
        smile = self._state.smiles[index]
        self.smile.show_smile(smile, self._state.spot)
        self.surface.show_smile(smile)
        self.term.choose(smile)
        self.range.choose(smile)
        self._describe(smile)

    def _switch(self) -> None:
        self._pages.setCurrentWidget(
            {"smile": self.smile, "term": self.term, "range": self.range}[self.shown.value]
        )
        if self._state.smiles:
            self._describe(self._state.smiles[self.expiry.currentIndex()])

    def _describe(self, smile: SmileState) -> None:
        self.caption.setText(
            {
                "smile": "Each point is one strike. Where it is higher, options cost more.",
                "term": smile.volatility_text,
                "range": smile.range_text,
            }[self.shown.value]
        )
