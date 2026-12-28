"""The volatility surface screen: the 3D surface beside one expiry's 2D smile."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QLabel, QSplitter, QVBoxLayout, QWidget

from vol_surface.interface_adapters.build_surface.controller import BuildSurfaceController
from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.result_header import ResultHeader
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
        self.expiry = QComboBox()
        self.expiry.currentIndexChanged.connect(self._show_smile)
        self.smile = SmilePlot()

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
        smile_card = Card("Smile")
        smile_card.body.addWidget(self.expiry)
        smile_card.body.addWidget(self.smile, 1)
        self.charts.addWidget(surface_card)
        self.charts.addWidget(smile_card)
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
        self._list_expiries([smile.label for smile in state.smiles])

    def _list_expiries(self, labels: list[str]) -> None:
        """Keep the chosen expiry if it is still there. Otherwise choose the one with most data."""
        chosen = self.expiry.currentText()
        self.expiry.blockSignals(True)  # show one smile at the end, not one per change
        self.expiry.clear()
        self.expiry.addItems(labels)
        if chosen in labels:
            self.expiry.setCurrentText(chosen)
        elif labels:
            sizes = [len(smile.strikes) for smile in self._state.smiles]
            self.expiry.setCurrentIndex(sizes.index(max(sizes)))
        self.expiry.blockSignals(False)
        self._show_smile(self.expiry.currentIndex())

    def _show_smile(self, index: int) -> None:
        if index < 0:  # the list of expiries was emptied
            self.smile.clear_smile()
        else:
            smile = self._state.smiles[index]
            self.smile.show_smile(smile, self._state.spot)
            self.surface.show_smile(smile)
