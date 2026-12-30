"""Drives the real screen, wired as in the app, against the demo data."""

import threading
from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_chain_view, now
from vol_surface.data_access.demo_gateway import DemoGateway
from vol_surface.use_cases.gateways import LoadedChain, OptionsChainGateway
from vol_surface.view.chain_view import ChainView
from vol_surface.view.shared_ticker import SharedTicker

Open = Callable[[OptionsChainGateway], ChainView]


@pytest.fixture
def open_view() -> Iterator[Open]:
    app = QApplication.instance() or QApplication([])
    views: list[ChainView] = []

    def build(gateway: OptionsChainGateway) -> ChainView:
        view = build_chain_view(gateway, SharedTicker())
        view.resize(1000, 700)
        view.show()
        app.processEvents()
        views.append(view)
        return view

    yield build
    for view in views:
        view.close()


def wait(view: ChainView) -> None:
    for _ in range(500):  # up to 5 seconds, handling Qt events meanwhile
        if view.bar.button.isEnabled():
            return
        QTest.qWait(10)
    pytest.fail("the chain did not finish loading")


def load(view: ChainView, ticker: str) -> None:
    view.bar.ticker.setText(ticker)
    QTest.mouseClick(view.bar.button, Qt.MouseButton.LeftButton)
    wait(view)


def test_shows_the_chain_and_what_was_removed(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    assert view.header.facts["Spot price"] == "100.00"
    assert view.header.facts["Quotes kept"] == f"{view.table.rowCount()} of 294"
    assert "bounds" in view.header.detail.text()
    assert not view.header.detail.isVisible()  # until the user asks for it
    view.header.line.linkActivated.emit("#")
    assert view.header.detail.isVisible()
    assert view.table.rowCount() > 100
    assert not view.header.error.isVisible()


def hover(view: ChainView, strike: float) -> str:
    box = view.chart.getPlotItem().vb
    x = box.mapViewToScene(QPointF(strike, 0)).x()
    QTest.mouseMove(view.chart.viewport(), QPoint(round(x), view.chart.height() // 2))
    QTest.qWait(10)
    return view.chart.readout.text() if view.chart.readout.isVisible() else ""


def test_draws_calls_up_and_puts_down(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    assert view.chart.isVisible()
    expiry = view._state.expiries[view.expiry.currentIndex()]
    assert len(expiry.strikes) == max(len(other.strikes) for other in view._state.expiries)
    for bars, sign, side in ((view.chart.calls, 1, "call"), (view.chart.puts, -1, "put")):
        assert list(bars.opts["x"]) == [strike.strike for strike in expiry.strikes]
        quotes = [getattr(strike, side) for strike in expiry.strikes]
        expected = [sign * quote.volume if quote else 0 for quote in quotes]
        assert list(bars.opts["height"]) == expected
        assert f"{sum(map(abs, expected)):,}" in view.legend.text()


def test_can_show_open_interest_and_another_expiry(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    volumes = list(view.chart.calls.opts["height"])
    view.measure.buttons["open interest"].click()
    held = list(view.chart.calls.opts["height"])
    assert sum(held) > sum(volumes)
    assert "open" in view.chart.getPlotItem().getAxis("left").labelText
    view.expiry.setCurrentIndex(1)
    strikes = [strike.strike for strike in view._state.expiries[1].strikes]
    assert list(view.chart.calls.opts["x"]) == strikes
    load(view, "demo")
    assert view.expiry.currentIndex() == 1  # a reload keeps what was chosen


def test_hovering_reads_both_prices_of_the_nearest_strike(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    strikes = view._state.expiries[view.expiry.currentIndex()].strikes
    for strike in (strikes[0], strikes[len(strikes) // 2], strikes[-1]):
        text = hover(view, strike.strike + 1)
        assert f"Strike {strike.strike:,.2f}" in text
        for side in (strike.call, strike.put):
            assert (side.summary if side else "no reliable quote") in text
    view.chart.leaveEvent(QEvent(QEvent.Type.Leave))
    assert not view.chart.readout.isVisible()


def test_table_is_one_click_away(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    assert not view.table.isVisible()
    view.shown_as.buttons["table"].click()
    assert view.table.isVisible()
    assert not view.chart.isVisible()


def test_errors_replace_the_previous_chain(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    load(view, "nope")
    assert "NOPE" in view.header.error.text()
    assert view.table.rowCount() == 0
    assert not view.header.facts
    assert not view.results.isVisible()
    assert not len(view.chart.calls.opts["x"])


class BlockingGateway(OptionsChainGateway):
    def __init__(self) -> None:
        self.release = threading.Event()
        self.threads: list[threading.Thread] = []

    def load(self, ticker: str) -> LoadedChain:
        self.threads.append(threading.current_thread())
        self.release.wait(5)
        return DemoGateway(now).load(ticker)


def test_loading_keeps_the_window_responsive_and_runs_once(open_view: Open) -> None:
    gateway = BlockingGateway()
    view = open_view(gateway)
    assert view.header.hint.isVisible()
    QTest.keyClicks(view.bar.ticker, "demo")
    QTest.keyClick(view.bar.ticker, Qt.Key.Key_Return)
    assert view.header.progress.isVisible()
    assert view.header.loading.running
    assert not view.header.hint.isVisible()
    QTest.keyClick(view.bar.ticker, Qt.Key.Key_Return)  # ignored while loading
    gateway.release.set()
    wait(view)
    assert len(gateway.threads) == 1
    assert gateway.threads[0] is not threading.main_thread()
    assert not view.header.progress.isVisible()
    assert not view.header.loading.running
    assert view.table.rowCount() > 0


class BuggyGateway(OptionsChainGateway):
    def load(self, ticker: str) -> LoadedChain:
        raise RuntimeError("bug")


def test_unexpected_errors_are_shown_and_loading_ends(open_view: Open) -> None:
    view = open_view(BuggyGateway())
    load(view, "demo")
    assert "went wrong" in view.header.error.text()
