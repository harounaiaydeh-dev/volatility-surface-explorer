"""The volatility surface screen: the 3D surface with 2D charts of its expiries."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.build_surface.controller import BuildSurfaceController
from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState, SmileState
from vol_surface.interface_adapters.explain_screen.screens import describe_surface
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.date_line import DateLine
from vol_surface.view.expiry_picker import ExpiryPicker
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.range_plot import RangePlot
from vol_surface.view.result_header import ResultHeader
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.sketches import draw_surface
from vol_surface.view.smile_plot import SmilePlot
from vol_surface.view.start_page import StartPage
from vol_surface.view.style import CHOSEN, COMPARED, MUTED_STYLE
from vol_surface.view.surface_plot import SurfacePlot
from vol_surface.view.term_plot import TermPlot
from vol_surface.view.ticker_bar import TickerBar

_NO_COMPARISON = "Compare dates"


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

        self.header = ResultHeader()
        self.bar.started.connect(self.header.start_loading)
        self.bar.finished.connect(self.header.stop_loading)
        self.start = StartPage(
            "See how far a stock is expected to move",
            "Every option price hides a guess at how much the stock will swing. "
            "This turns them all into one surface that you can rotate and explore.",
            draw_surface,
            self.bar,
        )

        self.surface = SurfacePlot()
        self.dates = DateLine()
        self.dates.changed.connect(self._refresh)
        self.compared = ExpiryPicker()
        self.compared.currentIndexChanged.connect(self._refresh)
        self.compared.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.shown = SegmentedControl([("By strike", "smile"), ("By date", "term")])
        self.shown.changed.connect(self._refresh)
        self.smile, self.term, self.range = SmilePlot(), TermPlot(), RangePlot(self.dates)

        self.charts = QWidget()
        charts = QVBoxLayout(self.charts)
        charts.setContentsMargins(0, 0, 0, 0)
        charts.setSpacing(16)
        sides = QSplitter(Qt.Orientation.Horizontal)
        sides.setHandleWidth(48)
        sides.setChildrenCollapsible(False)
        sides.addWidget(self.surface)
        sides.addWidget(self._volatility_side())
        sides.setSizes([700, 420])
        charts.addWidget(sides, 5)
        charts.addWidget(self._price_side(), 2)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.addWidget(self.header)
        layout.addWidget(self.start, 1)
        layout.addWidget(self.charts, 1)
        layout.addStretch(0)

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def _volatility_side(self) -> QWidget:
        """What stands out about the volatilities, with the chart that shows it."""
        side, layout = _column()
        self.title = QLabel()
        self.title.setObjectName("finding")
        self.title.setWordWrap(True)
        self.caption = _muted()
        self._pages = QStackedWidget()
        self._pages.addWidget(self.smile)
        self._pages.addWidget(self.term)
        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(self.shown)
        controls.addStretch(1)
        controls.addWidget(self.compared)
        layout.addWidget(self.title)
        layout.addWidget(self.caption)
        layout.addSpacing(8)
        layout.addWidget(self._pages, 1)
        layout.addLayout(controls)
        return side

    def _price_side(self) -> QWidget:
        """The expected prices, on top of the dates to choose from."""
        side, layout = _column()
        title = QLabel("Where options put the price, two times in three")
        title.setObjectName("cardTitle")
        self.hint = _muted()
        layout.addWidget(title)
        layout.addWidget(self.hint)
        layout.addWidget(self.range, 1)
        layout.addWidget(self.dates)
        return side

    def _show_unexpected_error(self) -> None:
        self._show(
            BuildSurfaceState(error="Something went wrong while building the surface. Try again.")
        )

    def _show(self, state: BuildSurfaceState) -> None:
        self._state = state
        self.start.setVisible(not state.facts)
        self.header.show_result(state.error, state.notice, state.facts, state.detail)

        self.charts.setVisible(state.surface is not None)
        if state.surface is None:
            self.surface.clear_surface()
        else:
            self.surface.show_surface(state.surface)
        self.term.show_outlooks(state.smiles)
        self.range.show_outlooks(state.smiles, state.spot)
        labels = [smile.label for smile in state.smiles]
        # Counted as the largest, so that nothing is compared until the user asks for it.
        self.compared.show_expiries([_NO_COMPARISON, *labels], [1] + [0] * len(labels))
        self.dates.show_dates(
            labels,
            [smile.years for smile in state.smiles],
            [len(smile.strikes) for smile in state.smiles],
        )

    def context(self) -> ScreenContext:
        smile, compared = self._chosen()
        return describe_surface(self._state, smile, self.shown.value, compared)

    def _chosen(self) -> tuple[SmileState | None, SmileState | None]:
        """The chosen expiry, and the one to compare it with."""
        smiles, index = self._state.smiles, self.dates.index
        if not 0 <= index < len(smiles):  # the dates are still those of the previous surface
            return None, None
        other = self.compared.currentIndex() - 1  # the first entry stands for no comparison
        compare = self.shown.value == "smile" and 0 <= other < len(smiles) and other != index
        return smiles[index], smiles[other] if compare else None

    def _refresh(self) -> None:
        """Show what the date and the controls ask for."""
        self.context_changed.emit()
        by_strike = self.shown.value == "smile"
        self.compared.setVisible(by_strike)
        self._pages.setCurrentWidget(self.smile if by_strike else self.term)
        smile, compared = self._chosen()
        if smile is None:
            self.smile.clear_smile()
            return

        self.smile.show_smile(smile, self._state.spot, compared)
        self.surface.show_smile(smile, compared)
        self.term.choose(smile)
        self.title.setText(smile.title if by_strike else self._state.term_title)
        if not by_strike:
            self.caption.setText(smile.volatility_text)
        elif compared is None:
            self.caption.setText(f"Volatility at each strike, {smile.label}")
        else:
            self.caption.setText(
                f'<span style="color: {CHOSEN}">\N{BLACK CIRCLE} {smile.label}</span> &nbsp; '
                f'<span style="color: {COMPARED}">\N{BLACK SQUARE} {compared.label}</span>'
            )
        self.hint.setText(
            smile.range_text  # says why there is none
            if smile.outlook is None
            else "A measure of uncertainty, not a forecast. Click a date to look at it."
        )


def _column() -> tuple[QWidget, QVBoxLayout]:
    side = QWidget()
    layout = QVBoxLayout(side)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    return side, layout


def _muted(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet(MUTED_STYLE)
    return label
