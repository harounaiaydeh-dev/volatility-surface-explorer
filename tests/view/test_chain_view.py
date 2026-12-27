"""Drives the real screen, wired as in the app, against the demo data."""

import threading
from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import Qt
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
    assert view.table.rowCount() > 100
    assert not view.header.error.isVisible()


def test_errors_replace_the_previous_chain(open_view: Open) -> None:
    view = open_view(DemoGateway(now))
    load(view, "demo")
    load(view, "nope")
    assert "NOPE" in view.header.error.text()
    assert view.table.rowCount() == 0
    assert not view.header.facts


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
    assert view.bar.progress.isVisible()
    assert view.bar.loading.running
    assert not view.header.hint.isVisible()
    QTest.keyClick(view.bar.ticker, Qt.Key.Key_Return)  # ignored while loading
    gateway.release.set()
    wait(view)
    assert len(gateway.threads) == 1
    assert gateway.threads[0] is not threading.main_thread()
    assert not view.bar.progress.isVisible()
    assert not view.bar.loading.running
    assert view.table.rowCount() > 0


class BuggyGateway(OptionsChainGateway):
    def load(self, ticker: str) -> LoadedChain:
        raise RuntimeError("bug")


def test_unexpected_errors_are_shown_and_loading_ends(open_view: Open) -> None:
    view = open_view(BuggyGateway())
    load(view, "demo")
    assert "went wrong" in view.header.error.text()
