"""Drives the real screen, wired as in the app, against the demo data."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_arbitrage_view, now
from vol_surface.data_access.demo_gateway import DemoGateway
from vol_surface.interface_adapters.check_arbitrage.state import (
    CheckArbitrageState,
    FindingState,
    MoveChart,
    PriceChart,
)
from vol_surface.view.arbitrage_view import ArbitrageView
from vol_surface.view.hover_plot import HoverPlot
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
    assert view.header.facts["Problems found"] == "3"
    assert view.table.rowCount() == 3
    problems = set()
    for row in range(3):
        _, problem, details, profit = (view.table.item(row, column).text() for column in range(4))
        assert details.endswith("sell the 85 call")
        assert float(profit) > 0
        problems.add(problem)
    assert len(problems) == 3


def hover(plot: HoverPlot, x: float) -> str:
    QApplication.processEvents()
    pixel = plot.getPlotItem().vb.mapViewToScene(QPointF(x, 0)).x()
    QTest.mouseMove(plot.viewport(), QPoint(round(pixel), plot.height() // 2))
    QTest.qWait(10)
    return plot.readout.text() if plot.readout.isVisible() else ""


def test_charts_each_problem_when_it_is_chosen(view: ArbitrageView) -> None:
    check(view, "demo")
    assert view.price_plot.isVisible()
    assert view.findings.count() == 3
    for row, finding in enumerate(view._state.findings):
        view.findings.setCurrentRow(row)
        chart = finding.chart
        assert isinstance(chart, PriceChart)
        assert view.explanation.text() == finding.explanation

        strikes, limits = view.price_plot.limit.getData()
        assert list(strikes) == sorted([strike for strike, _ in chart.buys] + [85])
        assert limits[list(strikes).index(85)] == chart.limit
        assert list(view.price_plot.excess.getData()[1]) == [chart.limit, chart.sell[1]]
        (left, right), (low, high) = view.price_plot.getPlotItem().vb.viewRange()
        assert left < 80 < 90 < right  # the trade and its neighbours, not the whole chain
        assert right - left < 60
        assert low < chart.limit < chart.sell[1] < high


def test_problems_stay_readable_in_a_narrow_window(view: ArbitrageView) -> None:
    check(view, "demo")
    wide = view.findings.sizeHintForRow(0)
    view.findings.setFixedWidth(160)
    QApplication.processEvents()
    assert view.findings.visualItemRect(view.findings.item(0)).height() > wide


def test_hovering_reads_the_prices_of_a_strike(view: ArbitrageView) -> None:
    check(view, "demo")
    assert "Strike 85.00" in hover(view.price_plot, 86)


def test_charts_a_problem_between_expiries(view: ArbitrageView) -> None:
    chart = MoveChart((0.25, 0.5, 1.0), (20, 14, 30), near=(0.25, 20), far=(0.5, 14))
    finding = FindingState("Falls", "0.25 to 0.50 years", "It falls.", chart)
    view._show(CheckArbitrageState(rows=(("", "", "", ""),), findings=(finding,)))
    assert view.move_plot.isVisible()
    assert not view.price_plot.isVisible()
    assert [list(axis) for axis in view.move_plot.limit.getData()] == [[0.25, 0.5], [20, 20]]
    assert "14.0% move" in hover(view.move_plot, 0.52)


def test_table_is_one_click_away(view: ArbitrageView) -> None:
    check(view, "demo")
    assert not view.table.isVisible()
    view.shown_as.buttons["table"].click()
    assert view.table.isVisible()
    assert not view.price_plot.isVisible()


def test_errors_replace_the_previous_result(view: ArbitrageView) -> None:
    check(view, "demo")
    check(view, "nope")
    assert "NOPE" in view.header.error.text()
    assert view.table.rowCount() == 0
    assert not view.header.facts
    assert view.findings.count() == 0
    assert not view.results.isVisible()
