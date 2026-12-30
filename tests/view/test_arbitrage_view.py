"""Drives the real screen, wired as in the app, against the demo data."""

from collections.abc import Iterator
from itertools import combinations

import pytest
from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_arbitrage_view, now
from vol_surface.data_access.demo_gateway import DemoGateway
from vol_surface.interface_adapters.check_arbitrage.state import (
    CheckArbitrageState,
    FindingChart,
    MarkState,
)
from vol_surface.view.arbitrage_view import ArbitrageView
from vol_surface.view.shared_ticker import SharedTicker


@pytest.fixture
def view() -> Iterator[ArbitrageView]:
    app = QApplication.instance() or QApplication([])
    view = build_arbitrage_view(DemoGateway(now), SharedTicker())
    view.resize(1000, 700)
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
    assert view.title.text() == "3 pricing problems found"
    assert view.table.rowCount() == 3
    problems = set()
    for row in range(3):
        _, problem, details, profit = (view.table.item(row, column).text() for column in range(4))
        assert details.endswith("sell the 85 call")
        assert float(profit) > 0
        problems.add(problem)
    assert len(problems) == 3


def test_charts_each_problem_when_it_is_chosen(view: ArbitrageView) -> None:
    check(view, "demo")
    assert view.chart.isVisible()
    assert view.findings.count() == 3
    assert view.findings.currentRow() == 0
    for row, finding in enumerate(view._state.findings):
        view.findings.setCurrentRow(row)
        assert view.note.text() == finding.note
        assert finding.chart.wrong_by in view.chart.accessibleDescription()
        wrong = view.chart.place(finding.chart.wrong.x, finding.chart.wrong.y)
        limit = view.chart.place(finding.chart.wrong.x, finding.chart.limit)
        assert wrong.x() == limit.x()
        assert wrong.y() < limit.y() - 5  # far enough apart to see


def test_texts_on_the_chart_stay_apart(view: ArbitrageView) -> None:
    check(view, "demo")
    for size in (QSize(380, 220), QSize(600, 300), QSize(900, 500)):
        view.chart.resize(size)
        for finding in view._state.findings:
            view.chart.show_finding(finding.chart)
            boxes = view.chart.boxes()
            for box in boxes:
                assert QRectF(view.chart.rect()).contains(box)
            for one, other in combinations(boxes, 2):
                assert not one.intersects(other)


def test_problems_stay_readable_in_a_narrow_window(view: ArbitrageView) -> None:
    check(view, "demo")
    wide = view.findings.sizeHintForRow(0)
    view.findings.setFixedWidth(160)
    QApplication.processEvents()
    assert view.findings.visualItemRect(view.findings.item(0)).height() > wide


def test_a_long_list_gives_every_problem_the_same_room(view: ArbitrageView) -> None:
    check(view, "demo")
    findings = view._state.findings[:1] * 40
    view._show(CheckArbitrageState(title="40 problems", findings=findings))
    for width in (400, 260, 400):
        view.findings.setFixedWidth(width)
        QApplication.processEvents()
        view.findings.setCurrentRow(39)
        items = [view.findings.item(row) for row in range(40)]
        heights = {view.findings.visualItemRect(item).height() for item in items}
        assert heights == {view.findings.sizeHintForRow(0)}


def test_hovering_reads_the_prices_of_a_strike(view: ArbitrageView) -> None:
    check(view, "demo")
    x = round(view.chart.place(90, 0).x())
    QTest.mouseMove(view.chart, QPoint(x + 3, 60))
    QTest.qWait(10)
    assert view.chart.readout.isVisible()
    assert "Strike 90.00" in view.chart.readout.text()
    view.chart.leaveEvent(QEvent(QEvent.Type.Leave))
    assert not view.chart.readout.isVisible()


def test_draws_a_chart_with_nothing_beside_the_wrong_value(view: ArbitrageView) -> None:
    wrong = MarkState(100, 5, "Sell")
    view.chart.show_finding(FindingChart("Strike", (), (), wrong, "5 too much", 0))
    assert not view.chart.grab().isNull()


def test_keyboard_moves_through_the_problems(view: ArbitrageView) -> None:
    check(view, "demo")
    view.findings.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.TabFocusReason))
    assert view.findings.ring
    QTest.keyClick(view.findings, Qt.Key.Key_Down)
    assert view.note.text() == view._state.findings[1].note
    view._show(CheckArbitrageState())  # with a chosen problem that is not the first
    assert view.findings.count() == 0


def test_says_so_when_there_are_no_problems(view: ArbitrageView) -> None:
    check(view, "demo")
    view._show(CheckArbitrageState(title="No problems", detail="All prices agree."))
    assert view.title.isVisible()
    assert view.caption.text() == "All prices agree."
    assert not view.chart.isVisible()
    assert not view.show_table.isVisible()


def test_table_is_one_click_away(view: ArbitrageView) -> None:
    check(view, "demo")
    assert not view.table.isVisible()
    view.show_table.click()
    assert view.table.isVisible()
    assert not view.chart.isVisible()
    view.show_table.click()
    assert view.chart.isVisible()


def test_errors_replace_the_previous_result(view: ArbitrageView) -> None:
    check(view, "demo")
    check(view, "nope")
    assert "NOPE" in view.header.error.text()
    assert view.table.rowCount() == 0
    assert not view.header.facts
    assert view.findings.count() == 0
    assert not view.results.isVisible()
