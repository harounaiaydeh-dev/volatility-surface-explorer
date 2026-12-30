"""Drives the real screen, wired as in the app, from typed input to displayed text."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_pricing_view
from vol_surface.view.pricing_view import TYPING_PAUSE_MS, PricingView
from vol_surface.view.style import NO_VALUE


@pytest.fixture
def view() -> Iterator[PricingView]:
    app = QApplication.instance() or QApplication([])
    view = build_pricing_view()
    view.show()
    app.processEvents()
    yield view
    view.close()


def fill(view: PricingView, field: str, text: str) -> None:
    """Replace a field's text as a user would, then wait for the pause that prices it."""
    box = view.fields[field].input
    box.setFocus()
    box.selectAll()
    QTest.keyClick(box, Qt.Key.Key_Backspace)
    QTest.keyClicks(box, text)
    QTest.qWait(TYPING_PAUSE_MS + 50)


def greeks(view: PricingView) -> dict[str, str]:
    return {tile.name.text(): tile.value.text() for tile in view.greeks.values()}


def marked(view: PricingView) -> set[str]:
    return {name for name, field in view.fields.items() if field.error.text()}


def test_opens_with_a_price(view: PricingView) -> None:
    assert view.price.text() == "10.4506"
    assert not view.price_note.text()
    assert greeks(view)["Delta"] == "0.6368"
    assert list(greeks(view)) == ["Delta", "Gamma", "Vega", "Theta", "Rho"]


def test_switching_type_reprices(view: PricingView) -> None:
    view.option_type.buttons["put"].click()
    assert view.price.text() == "5.5735"
    assert greeks(view)["Delta"] == "-0.3632"


def test_price_follows_typing(view: PricingView) -> None:
    fill(view, "volatility", "30")
    assert view.price.text() == "14.2313"


def test_half_typed_numbers_are_not_marked(view: PricingView) -> None:
    box = view.fields["spot"].input
    box.selectAll()
    QTest.keyClick(box, Qt.Key.Key_Backspace)
    assert not marked(view)
    QTest.keyClicks(box, "100")
    QTest.qWait(TYPING_PAUSE_MS + 50)
    assert not marked(view)


def test_enter_key_does_not_wait(view: PricingView) -> None:
    box = view.fields["volatility"].input
    box.selectAll()
    QTest.keyClicks(box, "30")
    QTest.keyClick(box, Qt.Key.Key_Return)
    assert view.price.text() == "14.2313"


def test_every_model_shows_greeks(view: PricingView) -> None:
    for _ in range(2):
        for name, button in view.model.buttons.items():
            button.click()
            QApplication.processEvents()
            assert NO_VALUE not in greeks(view).values(), name
            assert float(greeks(view)["Delta"]) == pytest.approx(0.6368, abs=0.02), name
            assert all(tile.value.isVisible() for tile in view.greeks.values()), name


def test_monte_carlo_shows_its_error(view: PricingView) -> None:
    view.model.buttons["Monte Carlo"].click()
    assert float(view.price.text()) == pytest.approx(10.45, abs=0.5)
    assert "standard error" in view.price_note.text()


def test_american_put_has_its_own_price_and_greeks(view: PricingView) -> None:
    view.option_type.buttons["put"].click()
    view.model.buttons["American tree"].click()
    assert float(view.price.text()) == pytest.approx(6.09, abs=0.005)  # 5.5735 if European
    assert float(greeks(view)["Delta"]) == pytest.approx(-0.411, abs=0.002)  # -0.3632 if European
    assert not view.price_note.text()


def test_american_tree_reports_extreme_inputs(view: PricingView) -> None:
    view.model.buttons["American tree"].click()
    fill(view, "volatility", "5000")
    assert "too extreme" in view.price_note.text()
    assert view.price.text() == NO_VALUE


def test_bad_fields_are_marked_and_the_old_price_cleared(view: PricingView) -> None:
    fill(view, "spot", "abc")
    fill(view, "volatility", "0")
    assert marked(view) == {"spot", "volatility"}
    assert view.price.text() == NO_VALUE
    assert set(greeks(view).values()) == {NO_VALUE}

    fill(view, "spot", "100")
    fill(view, "volatility", "20")
    assert view.price.text() == "10.4506"
    assert not marked(view)


def test_errors_do_not_move_the_cursor(view: PricingView) -> None:
    fill(view, "spot", "abc")
    fill(view, "strike", "90")
    assert marked(view) == {"spot"}
    assert view.focusWidget() is view.fields["strike"].input


def test_extreme_inputs_show_a_message(view: PricingView) -> None:
    fill(view, "volatility", "1e200")
    assert "too extreme" in view.price_note.text()
    assert view.price.text() == NO_VALUE


def test_tiles_stay_put_when_the_price_goes(view: PricingView) -> None:
    before = view.greeks["Delta"].pos()
    fill(view, "spot", "abc")
    assert view.greeks["Delta"].pos() == before
    fill(view, "spot", "100")
    view.model.buttons["Monte Carlo"].click()
    QApplication.processEvents()
    assert view.greeks["Delta"].pos() == before
