"""Drives the real screen, wired as in the app, against the demo data."""

import threading
from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_chain_view, now
from vol_surface.data_access.demo_gateway import DemoGateway
from vol_surface.interface_adapters.load_chain.state import QuoteState, StrikeState
from vol_surface.use_cases.gateways import LoadedChain, OptionsChainGateway
from vol_surface.view.chain_plot import round_step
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
    kept = sum(len(expiry.rows) for expiry in view._state.expiries)
    assert view.header.facts["Quotes kept"] == f"{kept} of 294"
    assert "bounds" in view.header.detail.text()
    assert not view.header.detail.isVisible()  # until the user asks for it
    view.header.line.linkActivated.emit("#")
    assert view.header.detail.isVisible()
    assert kept > 100
    assert not view.header.error.isVisible()


def hover(view: ChainView, strike: float) -> str:
    x = round(view.chart.place(strike))
    QTest.mouseMove(view.chart, QPoint(x, view.chart.height() // 2))
    QTest.qWait(10)
    return view.chart.readout.text() if view.chart.readout.isVisible() else ""


def test_draws_calls_up_and_puts_down(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    assert view.chart.isVisible()
    expiry = view._state.expiries[view.dates.index]
    assert len(expiry.strikes) == max(len(other.strikes) for other in view._state.expiries)
    assert view.chart.calls == [
        strike.call.volume if strike.call else 0 for strike in expiry.strikes
    ]
    assert view.chart.puts == [strike.put.volume if strike.put else 0 for strike in expiry.strikes]
    assert view.title.text() == expiry.volume.title
    assert f"{sum(view.chart.calls):,} calls" in view.caption.text()
    assert f"{sum(view.chart.puts):,} puts" in view.caption.text()
    assert expiry.label in view.caption.text()


def test_bars_share_one_scale_and_stay_inside(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    bars = view.chart.bars()
    call, put = max(view.chart.calls), max(view.chart.puts)
    up = bars[view.chart.calls.index(call)][0]
    down = bars[view.chart.puts.index(put)][1]
    assert up.height() / call == pytest.approx(down.height() / put)
    assert up.bottom() < down.top()
    assert up.top() > 0
    assert down.bottom() < view.chart.height()
    for (above, below), calls, puts in zip(bars, view.chart.calls, view.chart.puts, strict=True):
        assert (above.height() > 0) == (calls > 0)
        assert (below.height() > 0) == (puts > 0)


def quote(count: int) -> QuoteState:
    return QuoteState(count, count, "")


@pytest.mark.parametrize(
    "strikes",
    [
        (),
        (StrikeState(100, call=quote(1)),),  # the price is the same, so there is no width to use
        (StrikeState(90, put=quote(0)), StrikeState(120, call=quote(0))),
        tuple(StrikeState(20 + i / 2, quote(i), quote(9)) for i in range(2000)),
    ],
)
def test_draws_unusual_chains(open_view: Open, strikes: tuple[StrikeState, ...]) -> None:
    chart = open_view(DemoGateway(now)).chart
    chart.show_strikes(strikes, 100, lambda quote: quote.volume)
    chart.resize(600, 300)
    assert not chart.grab().isNull()
    for up, down in chart.bars():
        assert 0 <= up.left() < up.right() <= chart.width()
        assert 0 <= up.top() <= down.bottom() <= chart.height()


@pytest.mark.parametrize(("least", "step"), [(0.3, 0.5), (1, 1), (1.2, 2), (4.1, 5), (70, 100)])
def test_axis_has_round_steps(least: float, step: float) -> None:
    assert round_step(least) == pytest.approx(step)


def test_can_show_open_interest_and_another_expiry(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    volumes = view.chart.calls
    view.measure.buttons["open interest"].click()
    assert sum(view.chart.calls) > sum(volumes)
    assert "still open" in view.caption.text()
    view.dates.choose(1)
    chosen = view._state.expiries[1]
    assert len(view.chart.calls) == len(chosen.strikes)
    assert view.title.text() == chosen.open_interest.title
    load(view, "demo")
    assert view.dates.index == 1  # a reload keeps what was chosen


def test_hovering_reads_both_prices_of_the_nearest_strike(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    strikes = view._state.expiries[view.dates.index].strikes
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
    view.show_table.click()
    assert view.table.isVisible()
    assert not view.chart.isVisible()
    view.dates.choose(0)
    assert view.table.rowCount() == len(view._state.expiries[0].rows)
    assert view.show_table.text() == "Show chart"
    view.show_table.click()
    assert view.chart.isVisible()


def test_errors_replace_the_previous_chain(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    load(view, "nope")
    assert "NOPE" in view.header.error.text()
    assert view.table.rowCount() == 0
    assert not view.header.facts
    assert not view.results.isVisible()
    assert not view.chart.calls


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
