"""Drives the real screen, wired as in the app, against the demo data."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_arbitrage_view, now
from vol_surface.data_access.demo_gateway import DemoGateway
from vol_surface.view.arbitrage_view import ArbitrageView
from vol_surface.view.shared_ticker import SharedTicker


@pytest.fixture
def view() -> Iterator[ArbitrageView]:
    app = QApplication.instance() or QApplication([])
    view = build_arbitrage_view(DemoGateway(now), SharedTicker())
    view.show()
    app.processEvents()
    yield view
    view.close()


def check(view: ArbitrageView, ticker: str) -> None:
    view.bar.ticker.setText(ticker)
    QTest.mouseClick(view.bar.button, Qt.MouseButton.LeftButton)
    for _ in range(500):  # up to 5 seconds, handling Qt events meanwhile
        if view.bar.button.isEnabled():
            return
        QTest.qWait(10)
    pytest.fail("the check did not finish")


def test_finds_the_overpriced_demo_call_and_nothing_else(view: ArbitrageView) -> None:
    """Each price check catches it in its own way. The surface is not affected."""
    check(view, "demo")
    assert view.header.facts["Problems found"] == "3"
    assert view.table.rowCount() == 3
    problems = set()
    for row in range(3):
        _, problem, details, profit = (view.table.item(row, column).text() for column in range(4))
        assert details.endswith("sell the 85 call")
        assert float(profit) > 0
        problems.add(problem)
    assert len(problems) == 3


def test_errors_replace_the_previous_result(view: ArbitrageView) -> None:
    check(view, "demo")
    check(view, "nope")
    assert "NOPE" in view.header.error.text()
    assert view.table.rowCount() == 0
    assert not view.header.facts
