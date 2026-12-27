"""Drives the real screen, wired as in the app, from typed input to displayed text."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_pricing_view
from vol_surface.view.pricing_view import PricingView


@pytest.fixture
def view() -> Iterator[PricingView]:
    app = QApplication.instance() or QApplication([])
    view = build_pricing_view()
    view.show()
    app.processEvents()
    yield view
    view.close()


def click(view: PricingView) -> None:
    QTest.mouseClick(view.price_button, Qt.MouseButton.LeftButton)


def greeks(view: PricingView) -> dict[str, str]:
    return {tile.name.text(): tile.value.text() for tile in view.greeks.values()}


def marked(view: PricingView) -> set[str]:
    return {name for name, field in view.fields.items() if field.error.text()}


def test_prices_a_call_then_a_put(view: PricingView) -> None:
    assert not view.price.isVisible()
    click(view)
    assert view.price.text() == "10.4506"
    assert not view.standard_error.isVisible()
    assert greeks(view)["Delta"] == "0.6368"

    view.option_type.buttons["put"].click()
    click(view)
    assert view.price.text() == "5.5735"
    assert greeks(view)["Delta"] == "-0.3632"
    assert list(greeks(view)) == ["Delta", "Gamma", "Vega", "Theta", "Rho"]


def test_enter_key_submits(view: PricingView) -> None:
    QTest.keyClick(view.fields["strike"].input, Qt.Key.Key_Return)
    assert view.price.text() == "10.4506"


def test_monte_carlo_shows_its_error_and_greeks_note(view: PricingView) -> None:
    view.model.buttons["Monte Carlo"].click()
    click(view)
    assert float(view.price.text()) == pytest.approx(10.45, abs=0.5)
    assert view.standard_error.isVisible()
    assert "Black-Scholes" in view.greeks_note.text()


def test_bad_fields_are_marked_and_the_old_price_cleared(view: PricingView) -> None:
    click(view)
    view.fields["spot"].input.setText("abc")
    view.fields["volatility"].input.setText("0")
    click(view)
    assert marked(view) == {"spot", "volatility"}
    assert not view.price.isVisible()
    assert set(greeks(view).values()) == {"\N{EN DASH}"}

    view.fields["spot"].input.setText("100")
    view.fields["volatility"].input.setText("20")
    click(view)
    assert view.price.text() == "10.4506"
    assert not marked(view)


def test_extreme_inputs_show_a_message(view: PricingView) -> None:
    view.fields["volatility"].input.setText("1e200")
    click(view)
    assert view.error.isVisible()
    assert not view.price.isVisible()
