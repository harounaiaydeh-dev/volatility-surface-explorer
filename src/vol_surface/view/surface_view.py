"""The volatility surface screen: the 3D surface beside one expiry's 2D smile."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QLabel, QSplitter, QVBoxLayout, QWidget

from vol_surface.interface_adapters.build_surface.controller import BuildSurfaceController
from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.smile_plot import SmilePlot
from vol_surface.view.style import ERROR_STYLE, MUTED_STYLE, show_text
from vol_surface.view.surface_plot import SurfacePlot
from vol_surface.view.ticker_bar import TickerBar


class SurfaceView(QWidget):
    # Moves state from the worker's thread to the UI thread, as in ChainView.
    _state_changed = Signal(object)

    def __init__(
        self,
        controller: BuildSurfaceController,
        view_model: ViewModel[BuildSurfaceState],
        starting_ticker: str = "",
    ) -> None:
        super().__init__()
        self._state = view_model.state
        self.bar = TickerBar(controller.build, "Build surface", starting_ticker)
        self.bar.failed.connect(self._show_unexpected_error)

        self.error = QLabel()
        self.error.setStyleSheet(ERROR_STYLE)
        self.notice = QLabel()
        self.notice.setStyleSheet("font-weight: 600;")
        self.summary = QLabel()
        self.usage = QLabel()

        self.surface = SurfacePlot()
        self.expiry = QComboBox()
        self.expiry.currentIndexChanged.connect(self._show_smile)
        self.smile = SmilePlot()

        self.charts = QSplitter(Qt.Orientation.Horizontal)
        hint = QLabel("Drag to rotate, scroll to zoom.")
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
        for label in (self.error, self.notice, self.summary, self.usage):
            label.setWordWrap(True)
            layout.addWidget(label)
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
        show_text(self.error, state.error)
        show_text(self.notice, state.notice)
        show_text(self.summary, state.summary)
        show_text(self.usage, state.usage)

        self.charts.setVisible(state.surface is not None)
        if state.surface is None:
            self.surface.clear_surface()
        else:
            self.surface.show_surface(state.surface)
        self.expiry.clear()
        self.expiry.addItems([smile.label for smile in state.smiles])

    def _show_smile(self, index: int) -> None:
        if index < 0:  # the list of expiries was emptied
            self.smile.clear_smile()
        else:
            self.smile.show_smile(self._state.smiles[index], self._state.spot)
