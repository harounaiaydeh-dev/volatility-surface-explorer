"""The pricing screen: a form on the left, the price and Greeks on the right."""

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.interface_adapters.price_option.state import PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel

ERROR_STYLE = "color: #d64545;"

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

        self.inputs: dict[str, QLineEdit] = {}
        self.field_errors: dict[str, QLabel] = {}
        self.option_type = QComboBox()
        self.option_type.addItem("Call", "call")
        self.option_type.addItem("Put", "put")
        self.model = QComboBox()
        self.model.addItems(model_names)
        self.price_button = QPushButton("Calculate price")
        self.price_button.clicked.connect(self._submit)

        self.price = QLabel()
        self.price.setStyleSheet("font-size: 32px; font-weight: 600;")
        self.standard_error = QLabel()
        self.greeks = QFormLayout()
        self.greeks_note = QLabel()
        self.error = QLabel()
        self.error.setStyleSheet(ERROR_STYLE)
        for label in (self.price, self.standard_error):
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        for label in (self.greeks_note, self.error):
            label.setWordWrap(True)

        layout = QHBoxLayout(self)
        layout.addWidget(self._build_form(), 1)
        layout.addWidget(self._build_results(), 1)

        view_model.subscribe(self._show)
        self._show(view_model.state)

    def _build_form(self) -> QWidget:
        box = QGroupBox("Option")
        form = QFormLayout(box)
        for name, label, value in FIELDS:
            line_edit = QLineEdit(value)
            line_edit.returnPressed.connect(self._submit)
            error = QLabel()
            error.setStyleSheet(ERROR_STYLE)
            form.addRow(label, line_edit)
            form.addRow("", error)
            self.inputs[name] = line_edit
            self.field_errors[name] = error
        form.addRow("Type", self.option_type)
        form.addRow("Pricing model", self.model)
        form.addRow(self.price_button)
        return box

    def _build_results(self) -> QWidget:
        box = QGroupBox("Result")
        layout = QVBoxLayout(box)
        layout.addWidget(self.error)
        layout.addWidget(self.price)
        layout.addWidget(self.standard_error)
        layout.addLayout(self.greeks)
        layout.addWidget(self.greeks_note)
        layout.addStretch()
        return box

    def _submit(self) -> None:
        self._controller.price(
            **{name: line_edit.text() for name, line_edit in self.inputs.items()},
            option_type=self.option_type.currentData(),
            model=self.model.currentText(),
        )

    def _show(self, state: PriceOptionState) -> None:
        for label, text in (
            (self.price, state.price),
            (self.standard_error, state.standard_error),
            (self.greeks_note, state.greeks_note),
            (self.error, state.error),
            *(
                (label, state.field_errors.get(name, ""))
                for name, label in self.field_errors.items()
            ),
        ):
            label.setText(text)
            label.setVisible(bool(text))

        while self.greeks.rowCount():
            self.greeks.removeRow(0)
        for name, value in state.greeks:
            self.greeks.addRow(name, QLabel(value))

        for name, line_edit in self.inputs.items():
            if name in state.field_errors:
                line_edit.setFocus()
                break
