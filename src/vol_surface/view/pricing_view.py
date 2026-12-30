"""The pricing screen: the price beside a form, with a chart and the Greeks below.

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
)

from vol_surface.interface_adapters.explain_screen.screens import describe_pricing
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.interface_adapters.price_option.state import PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.big_number import BigNumber
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.greek_tile import GreekTile
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.style import ERROR_STYLE, MUTED_STYLE, NO_VALUE
from vol_surface.view.text_field import TextField
from vol_surface.view.value_plot import ValuePlot

# (field name, label, starting value, unit)
FIELDS = (
    ("spot", "Stock price", "100", ""),
    ("strike", "Strike price", "100", ""),
    ("time_to_expiry", "Time to expiry", "1", "years"),
    ("volatility", "Volatility", "20", "%"),
    ("rate", "Interest rate", "5", "%"),
    ("dividend_yield", "Dividend yield", "0", "%"),
)
_COLUMNS = 3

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

        self.fields = {name: TextField(*rest) for name, *rest in FIELDS}
        self.option_type = SegmentedControl([("Call", "call"), ("Put", "put")])
        self.model = SegmentedControl([(name, name) for name in model_names])
        # Waits for a pause in typing, so that half-typed numbers are not marked as wrong.
        self._typing = QTimer(self)
        self._typing.setSingleShot(True)
        self._typing.setInterval(TYPING_PAUSE_MS)
        self._typing.timeout.connect(self._submit)

        self.heading = QLabel()
        self.heading.setStyleSheet(MUTED_STYLE)
        self.price = BigNumber()
        self.price_note = QLabel()  # how precise the price is, or why there is none
        self.price_note.setWordWrap(True)
        self.price_note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.chart = ValuePlot()
        self.greeks: dict[str, GreekTile] = {}
        self._greek_row = QHBoxLayout()
        self._greek_row.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(64)
        top.addLayout(self._build_price(), 2)
        top.addLayout(self._build_form(), 3)
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.addLayout(top)
        layout.addWidget(self.chart, 1)
        layout.addLayout(self._greek_row)

        view_model.subscribe(self._show)
        self.option_type.changed.connect(self._submit)
        self.model.changed.connect(self._submit)
        self._submit()

    def _build_price(self) -> QLayout:
        column = QVBoxLayout()
        column.setSpacing(4)
        for widget in (self.heading, self.price, self.price_note):
            column.addWidget(widget)
        column.addSpacing(8)
        column.addWidget(self.option_type, 0, Qt.AlignmentFlag.AlignLeft)
        column.addStretch()
        return column

    def _build_form(self) -> QLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(32)
        grid.setVerticalSpacing(4)
        for column in range(_COLUMNS):
            grid.setColumnStretch(column, 1)
            grid.setColumnMinimumWidth(column, 130)  # room for the error messages
        for position, field in enumerate(self.fields.values()):
            field.input.textEdited.connect(lambda _: self._typing.start())
            field.input.returnPressed.connect(self._submit)
            grid.addWidget(field, *divmod(position, _COLUMNS))
        form = QVBoxLayout()
        form.setSpacing(4)
        form.addLayout(grid)
        form.addWidget(self.model, 0, Qt.AlignmentFlag.AlignLeft)
        form.addStretch()
        return form

    def _submit(self) -> None:
        self._typing.stop()
        self._controller.price(
            **{name: field.input.text() for name, field in self.fields.items()},
            option_type=self.option_type.value,
            model=self.model.value,
        )

    def context(self) -> ScreenContext:
        inputs = {
            label: f"{self.fields[name].input.text()} {unit}".rstrip()
            for name, label, _, unit in FIELDS
        }
        return describe_pricing(inputs, self.option_type.value, self.model.value, self._state)

    def _show(self, state: PriceOptionState) -> None:
        self._state = state
        self.heading.setText(f"This {self.option_type.value} is worth")
        self.price.show_number(state.price or NO_VALUE)
        self.chart.show_values(state.values)
        self.price_note.setText(state.error or state.standard_error)
        self.price_note.setStyleSheet(ERROR_STYLE if state.error else MUTED_STYLE)
        for name, field in self.fields.items():
            field.show_error(state.field_errors.get(name, ""))

        for greek in state.greeks:
            if greek.name not in self.greeks:
                self.greeks[greek.name] = GreekTile()
                self._greek_row.addWidget(self.greeks[greek.name], 1)
            self.greeks[greek.name].show_greek(greek)
        if not state.greeks:  # keep the tiles, so that the screen does not jump
            for tile in self.greeks.values():
                tile.clear()
        self.context_changed.emit()
