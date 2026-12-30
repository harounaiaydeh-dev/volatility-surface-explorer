"""What the ticker screens show before there is a ticker."""

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import (
    build_arbitrage_view,
    build_chain_view,
    build_surface_view,
    now,
)
from vol_surface.data_access.demo_gateway import DemoGateway
from vol_surface.view.arbitrage_view import ArbitrageView
from vol_surface.view.chain_view import ChainView
from vol_surface.view.main_window import MainWindow
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.sketches import draw_bars, draw_misfit, draw_surface
from vol_surface.view.start_page import Sketch
from vol_surface.view.surface_view import SurfaceView

Screen = ChainView | SurfaceView | ArbitrageView


@pytest.fixture(params=[build_chain_view, build_surface_view, build_arbitrage_view])
def screen(request: pytest.FixtureRequest) -> Iterator[Screen]:
    app = QApplication.instance() or QApplication([])
    build: Callable[[DemoGateway, SharedTicker], Screen] = request.param
    screen = build(DemoGateway(now), SharedTicker(examples=("NOPE", "DEMO")))
    window = MainWindow()
    window.add_screen(screen, "Screen", screen.bar)
    window.show()
    app.processEvents()
    yield screen
    window.close()


def wait(screen: Screen) -> None:
    for _ in range(1000):  # up to 10 seconds, handling Qt events meanwhile
        if screen.bar.button.isEnabled():
            QTest.qWait(10)
            return
        QTest.qWait(10)
    pytest.fail("the task did not finish")


def test_says_how_to_begin(screen: Screen) -> None:
    assert screen.start.isVisible()
    assert screen.window().focusWidget() is screen.bar.ticker  # one can type at once


def test_an_example_is_loaded_with_one_click(screen: Screen) -> None:
    unknown, demo = screen.start.examples
    demo.click()
    assert not unknown.isEnabled()  # until it is done
    wait(screen)
    assert screen.bar.ticker.text() == "DEMO"
    assert not screen.start.isVisible()


def test_comes_back_with_an_error(screen: Screen) -> None:
    unknown, demo = screen.start.examples
    unknown.click()
    wait(screen)
    assert "NOPE" in screen.header.error.text()
    assert screen.start.isVisible()
    assert demo.isEnabled()


@pytest.mark.parametrize("sketch", [draw_bars, draw_surface, draw_misfit])
def test_drawings_stay_inside_their_area(sketch: Sketch) -> None:
    QApplication.instance() or QApplication([])
    image = QImage(400, 300, QImage.Format.Format_ARGB32)
    image.fill(QColor("transparent"))
    area = QRectF(50, 50, 300, 200)
    painter = QPainter(image)
    sketch(painter, area)
    painter.end()
    drawn = [
        (x, y)
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).alpha()
    ]
    assert len(drawn) > 500
    edge = area.adjusted(-2, -2, 2, 2)  # for lines along it
    assert all(edge.contains(x, y) for x, y in drawn)
