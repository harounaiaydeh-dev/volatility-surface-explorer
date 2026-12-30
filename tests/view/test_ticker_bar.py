"""Two bars that share a ticker, as two screens do."""

import threading
from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.ticker_bar import TickerBar


class Bars:
    def __init__(self, ticker: str = "") -> None:
        shared = SharedTicker(ticker)
        self.first_loads: list[str] = []
        self.second_loads: list[str] = []
        self.release = threading.Event()
        self.release.set()
        self.first = TickerBar(self._load_first, shared)
        self.second = TickerBar(self.second_loads.append, shared)

    def _load_first(self, ticker: str) -> None:
        self.release.wait(5)
        self.first_loads.append(ticker)

    def switch_to(self, bar: TickerBar) -> None:
        for other in (self.first, self.second):
            other.setVisible(other is bar)
        self.wait(bar)

    def submit(self, bar: TickerBar, ticker: str) -> None:
        bar.ticker.setText(ticker)
        QTest.keyClick(bar.ticker, Qt.Key.Key_Return)

    def wait(self, bar: TickerBar) -> None:
        for _ in range(500):  # up to 5 seconds, handling Qt events meanwhile
            if bar.button.isEnabled():
                return
            QTest.qWait(10)
        pytest.fail("the task did not finish")


@pytest.fixture
def app() -> Iterator[None]:
    app = QApplication.instance() or QApplication([])
    yield
    app.processEvents()


def test_nothing_loads_until_there_is_a_ticker(app: None) -> None:
    bars = Bars()
    bars.switch_to(bars.first)
    bars.switch_to(bars.second)
    assert not bars.first_loads
    assert not bars.second_loads


def test_starting_ticker_loads_when_each_bar_is_first_shown(app: None) -> None:
    bars = Bars("demo")
    bars.switch_to(bars.first)
    assert bars.first_loads == ["demo"]
    assert not bars.second_loads  # still hidden
    bars.switch_to(bars.second)
    assert bars.second_loads == ["demo"]


def test_other_bars_follow_a_new_ticker_once(app: None) -> None:
    bars = Bars("demo")
    bars.switch_to(bars.first)
    bars.switch_to(bars.second)
    bars.submit(bars.second, "abc")
    bars.wait(bars.second)

    bars.switch_to(bars.first)
    bars.switch_to(bars.second)
    bars.switch_to(bars.first)
    assert bars.first.ticker.text() == "abc"
    assert bars.first_loads == ["demo", "abc"]
    assert bars.second_loads == ["demo", "abc"]


def test_an_example_loads_like_a_typed_ticker(app: None) -> None:
    bars = Bars()
    bars.switch_to(bars.first)
    bars.first.load("abc")
    bars.wait(bars.first)
    assert bars.first.ticker.text() == "abc"
    bars.switch_to(bars.second)
    assert bars.second_loads == ["abc"]


def test_a_busy_bar_catches_up_when_it_finishes(app: None) -> None:
    bars = Bars()
    bars.first.show()
    bars.release.clear()
    bars.submit(bars.first, "old")
    bars.first.hide()
    bars.switch_to(bars.second)
    bars.submit(bars.second, "new")
    bars.wait(bars.second)

    bars.second.hide()
    bars.first.show()
    bars.release.set()
    QTest.qWait(50)
    bars.wait(bars.first)
    assert bars.first_loads == ["old", "new"]
