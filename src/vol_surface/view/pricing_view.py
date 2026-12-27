"""The pricing screen: a form on the left, the price and Greeks on the right."""

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.interface_adapters.price_option.state import PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.card import Card
from vol_surface.view.greek_tile import GreekTile
from vol_surface.view.segmented_control import SegmentedControl
from vol_surface.view.style import ERROR_STYLE, show_text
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


class PricingView(QWidget):
    def __init__(
        self,
        controller: PriceOptionController,
        view_model: ViewModel[PriceOptionState],
        model_names: Sequence[str],
    ) -> None:
        super().__init__()
        self._controller = controller

        self.fields = {name: TextField(label, value) for name, label, value in FIELDS}
        self.option_type = SegmentedControl([("Call", "call"), ("Put", "put")])
        self.model = SegmentedControl([(name, name) for name in model_names])
        self.price_button = QPushButton("Calculate price")
        self.price_button.clicked.connect(self._submit)

        self.price = QLabel()
        self.price.setStyleSheet("font-size: 44px; font-weight: 600;")
        self.standard_error = QLabel()
        self.greeks: dict[str, GreekTile] = {}
        self._greek_grid = QGridLayout()
        self._greek_grid.setSpacing(12)
        for column in range(6):
            self._greek_grid.setColumnStretch(column, 1)
        self.greeks_note = QLabel()
        self.error = QLabel()
        self.error.setStyleSheet(ERROR_STYLE)
        for label in (self.price, self.standard_error):
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        for label in (self.greeks_note, self.error):
            label.setWordWrap(True)

        layout = QHBoxLayout(self)
        layout.addWidget(self._build_form(), 1, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(self._build_results(), 1)

        view_model.subscribe(self._show)
        self._show(view_model.state)

    def _build_form(self) -> QWidget:
        card = Card("Option")
        card.body.addWidget(self.option_type)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(4)
        for position, field in enumerate(self.fields.values()):
            field.input.returnPressed.connect(self._submit)
            grid.addWidget(field, *divmod(position, 2))
        card.body.addLayout(grid)
        card.body.addWidget(QLabel("Pricing model"))
        card.body.addWidget(self.model)
        card.body.addWidget(self.price_button)
        return card

    def _build_results(self) -> QLayout:
        card = Card("Price")
        for label in (self.error, self.price, self.standard_error):
            card.body.addWidget(label)
        column = QVBoxLayout()
        column.setSpacing(12)
        column.addWidget(card)
        heading = QLabel("How the price reacts")
        heading.setObjectName("sectionTitle")
        column.addSpacing(8)
        column.addWidget(heading)
        column.addLayout(self._greek_grid)
        column.addWidget(self.greeks_note)
        column.addStretch()
        return column

    def _submit(self) -> None:
        self._controller.price(
            **{name: field.input.text() for name, field in self.fields.items()},
            option_type=self.option_type.value,
            model=self.model.value,
        )

    def _show(self, state: PriceOptionState) -> None:
        for label, text in (
            (self.price, state.price),
            (self.standard_error, state.standard_error),
            (self.greeks_note, state.greeks_note),
            (self.error, state.error),
        ):
            show_text(label, text)
        for name, field in self.fields.items():
            field.show_error(state.field_errors.get(name, ""))

        for greek in state.greeks:
            if greek.name not in self.greeks:
                self._add_tile(greek.name)
            self.greeks[greek.name].show_greek(greek)
        if not state.greeks:  # keep the tiles, so that the screen does not jump
            for tile in self.greeks.values():
                tile.clear()

        for name, field in self.fields.items():
            if name in state.field_errors:
                field.input.setFocus()
                break

    def _add_tile(self, name: str) -> None:
        """Two tiles on the first row, then three on each row after it."""
        position = len(self.greeks)
        self.greeks[name] = tile = GreekTile()
        if position < 2:
            self._greek_grid.addWidget(tile, 0, position * 3, 1, 3)
        else:
            row, column = divmod(position - 2, 3)
            self._greek_grid.addWidget(tile, row + 1, column * 2, 1, 2)
