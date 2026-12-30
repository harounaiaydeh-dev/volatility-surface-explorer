"""The pricing screen: a form on the left, the price and Greeks on the right.

There is no button. The price follows the form, which every model is fast enough for.
"""

from collections.abc import Sequence

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.explain_screen.screens import describe_pricing
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.interface_adapters.price_option.state import PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.greek_tile import GreekTile
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.style import ERROR_STYLE, MUTED_STYLE, NO_VALUE
from vol_surface.view.text_field import TextField

# (field name, label, starting value)
FIELDS = (
    ("spot", "Spot price", "100"),
    ("strike", "Strike price", "100"),
    ("time_to_expiry", "Time to expiry (years)", "1"),
    ("rate", "Interest rate (%)", "5"),
    ("dividend_yield", "Dividend yield (%)", "0"),
    ("volatility", "Volatility (%)", "20"),
)

TYPING_PAUSE_MS = 250


class PricingView(ExplainableScreen):
    def __init__(
        self,
        controller: PriceOptionController,
        view_model: ViewModel[PriceOptionState],
        model_names: Sequence[str],
    ) -> None:
        super().__init__()
        self._controller = controller
        self._state = view_model.state

        self.fields = {name: TextField(label, value) for name, label, value in FIELDS}
        self.option_type = SegmentedControl([("Call", "call"), ("Put", "put")])
        self.model = SegmentedControl([(name, name) for name in model_names])
        # Waits for a pause in typing, so that half-typed numbers are not marked as wrong.
        self._typing = QTimer(self)
        self._typing.setSingleShot(True)
        self._typing.setInterval(TYPING_PAUSE_MS)
        self._typing.timeout.connect(self._submit)

        self.price = QLabel()
        self.price.setStyleSheet("font-size: 44px; font-weight: 600;")
        self.price_note = QLabel()  # how precise the price is, or why there is none
        self.price_note.setMinimumHeight(18)  # always there, so that the tiles below stay put
        self.greeks: dict[str, GreekTile] = {}
        self._greek_grid = QGridLayout()
        self._greek_grid.setSpacing(24)
        for column in range(6):
            self._greek_grid.setColumnStretch(column, 1)
        for label in (self.price, self.price_note):
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.price_note.setWordWrap(True)

        layout = QHBoxLayout(self)
        layout.setSpacing(64)
        layout.addWidget(self._build_form(), 1, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(self._build_results(), 1)

        view_model.subscribe(self._show)
        self.option_type.changed.connect(self._submit)
        self.model.changed.connect(self._submit)
        self._submit()

    def _build_form(self) -> QWidget:
        card = Card("Option")
        card.body.addWidget(self.option_type)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(4)
        for column in range(2):
            grid.setColumnStretch(column, 1)
            grid.setColumnMinimumWidth(column, 130)  # room for the error messages
        for position, field in enumerate(self.fields.values()):
            field.input.textEdited.connect(lambda _: self._typing.start())
            field.input.returnPressed.connect(self._submit)
            grid.addWidget(field, *divmod(position, 2))
        card.body.addLayout(grid)
        card.body.addWidget(QLabel("Pricing model"))
        card.body.addWidget(self.model)
        return card

    def _build_results(self) -> QLayout:
        card = Card("Price")
        for label in (self.price, self.price_note):
            card.body.addWidget(label)
        column = QVBoxLayout()
        column.setSpacing(16)
        column.addWidget(card)
        heading = QLabel("How the price reacts")
        heading.setObjectName("sectionTitle")
        column.addSpacing(8)
        column.addWidget(heading)
        column.addLayout(self._greek_grid)
        column.addStretch()
        return column

    def _submit(self) -> None:
        self._typing.stop()
        self._controller.price(
            **{name: field.input.text() for name, field in self.fields.items()},
            option_type=self.option_type.value,
            model=self.model.value,
        )

    def context(self) -> ScreenContext:
        inputs = {label: self.fields[name].input.text() for name, label, _ in FIELDS}
        return describe_pricing(inputs, self.option_type.value, self.model.value, self._state)

    def _show(self, state: PriceOptionState) -> None:
        self._state = state
        self.price.setText(state.price or NO_VALUE)
        self.price_note.setText(state.error or state.standard_error)
        self.price_note.setStyleSheet(ERROR_STYLE if state.error else MUTED_STYLE)
        for name, field in self.fields.items():
            field.show_error(state.field_errors.get(name, ""))

        for greek in state.greeks:
            if greek.name not in self.greeks:
                self._add_tile(greek.name)
            self.greeks[greek.name].show_greek(greek)
        if not state.greeks:  # keep the tiles, so that the screen does not jump
            for tile in self.greeks.values():
                tile.clear()
        self.context_changed.emit()

    def _add_tile(self, name: str) -> None:
        """Two tiles on the first row, then three on each row after it."""
        position = len(self.greeks)
        self.greeks[name] = tile = GreekTile()
        if position < 2:
            self._greek_grid.addWidget(tile, 0, position * 3, 1, 3)
        else:
            row, column = divmod(position - 2, 3)
            self._greek_grid.addWidget(tile, row + 1, column * 2, 1, 2)
