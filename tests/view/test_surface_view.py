"""Drives the real screen, wired as in the app, against the demo data."""

import math
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vol_surface.app.main import build_surface_view, now
from vol_surface.data_access.demo_gateway import DemoGateway, demo_volatility
from vol_surface.view.hover_plot import HoverPlot
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.surface_plot import fit_camera, nearest_visible, nice_ticks, triangles
from vol_surface.view.surface_view import SurfaceView


@pytest.fixture
def view() -> Iterator[SurfaceView]:
    app = QApplication.instance() or QApplication([])
    view = build_surface_view(DemoGateway(now), SharedTicker())
    view.resize(1000, 700)  # about the size it has in the app
    view.show()
    app.processEvents()
    yield view
    view.close()


def build(view: SurfaceView, ticker: str) -> None:
    view.bar.ticker.setText(ticker)
    QTest.mouseClick(view.bar.button, Qt.MouseButton.LeftButton)
    for _ in range(500):  # up to 5 seconds, handling Qt events meanwhile
        if view.bar.button.isEnabled():
            QTest.qWait(50)  # until everything has its final place
            return
        QTest.qWait(10)
    pytest.fail("the surface did not finish building")


def test_recovers_the_volatility_the_demo_prices_were_made_from(view: SurfaceView) -> None:
    build(view, "demo")
    surface = view._state.surface
    assert surface is not None
    errors = [
        volatility / 100 - demo_volatility(100 * math.exp(k + 0.03 * years), years)
        for years, row in zip(surface.years, surface.volatilities, strict=True)
        for k, volatility in zip(surface.log_moneyness, row, strict=True)
        if volatility is not None
    ]
    assert len(errors) > 1000
    assert max(map(abs, errors)) < 0.02
    assert float(np.mean(np.abs(errors))) < 0.003


def test_selecting_an_expiry_shows_its_smile(view: SurfaceView) -> None:
    build(view, "demo")
    assert view.charts.isVisible()
    assert view.expiry.count() >= 5
    sizes = [len(smile.strikes) for smile in view._state.smiles]
    assert sizes[view.expiry.currentIndex()] == max(sizes)
    view.expiry.setCurrentIndex(0)
    first = view.smile.curve.getData()
    view.expiry.setCurrentIndex(3)
    strikes, volatilities = view.smile.curve.getData()
    assert datetime.strptime(view.expiry.currentText(), "%d %b %Y").date() > now().date()
    assert len(strikes) >= 3
    assert list(volatilities) != list(first[1])


def hover(plot: HoverPlot, x: float) -> str:
    QTest.qWait(50)  # until the chart is drawn, its scales are still the old ones
    pixel = plot.getPlotItem().vb.mapViewToScene(QPointF(x, 0)).x()
    QTest.mouseMove(plot.viewport(), QPoint(round(pixel), plot.height() // 2))
    QTest.qWait(10)
    return plot.readout.text() if plot.readout.isVisible() else ""


def test_volatility_by_expiry_recovers_the_demo_volatility(view: SurfaceView) -> None:
    build(view, "demo")
    view.shown.buttons["term"].click()
    assert view.term.isVisible()
    assert not view.smile.isVisible()
    years, volatilities = view.term.curve.getData()
    assert list(years) == [smile.years for smile in view._state.smiles]
    expected = [100 * demo_volatility(100 * math.exp(0.03 * t), t) for t in years]
    assert list(volatilities) == pytest.approx(expected, abs=0.5)
    low, high = view.term.getPlotItem().vb.viewRange()[1]
    assert high - low >= 5  # changes of a fraction of a point must not fill the chart

    smile = view._state.smiles[2]
    view.expiry.setCurrentIndex(2)
    assert view.term.chosen.getData()[0] == [smile.years]
    assert smile.label in view.caption.text()
    assert smile.label in hover(view.term, smile.years)


def test_price_range_widens_from_the_spot_price(view: SurfaceView) -> None:
    build(view, "demo")
    view.shown.buttons["range"].click()
    assert view.range.isVisible()
    lows, highs = view.range.low.getData()[1], view.range.high.getData()[1]
    assert lows[0] == highs[0] == 100
    assert np.all(np.diff(lows) < 0)
    assert np.all(np.diff(highs) > 0)

    view.expiry.setCurrentIndex(4)
    smile = view._state.smiles[4]
    assert smile.outlook is not None
    assert list(view.range.chosen.getData()[1]) == [smile.outlook.low, smile.outlook.high]
    assert view.caption.text() == smile.range_text
    assert smile.label in hover(view.range, smile.years)


def test_an_expiry_without_an_outlook_is_left_out(view: SurfaceView) -> None:
    build(view, "demo")
    state = view._state
    first = replace(state.smiles[0], outlook=None, volatility_text="No figure.")
    view._show(replace(state, smiles=(first, *state.smiles[1:])))
    view.expiry.setCurrentIndex(0)
    view.shown.buttons["term"].click()
    assert len(view.term.curve.getData()[0]) == len(state.smiles) - 1
    assert not len(view.term.chosen.getData()[0])
    assert view.caption.text() == "No figure."


def test_two_expiries_can_be_compared(view: SurfaceView) -> None:
    build(view, "demo")
    view.expiry.setCurrentIndex(5)
    assert not view.surface.compared_line.visible()

    first, second = view._state.smiles[5], view._state.smiles[3]
    view.compared.setCurrentText(second.label)
    assert tuple(view.smile.curve.getData()[0]) == first.strikes
    assert tuple(view.smile.compared.getData()[0]) == second.strikes
    assert view.surface.compared_line.visible()
    assert "Blue line" in view.hint.text()
    assert first.label in view.caption.text() and second.label in view.caption.text()

    both = next(strike for strike in first.strikes if strike in second.strikes)
    text = hover(view.smile, both)
    assert f"{first.label}: {first.volatilities[first.strikes.index(both)]:.2f}%" in text
    assert f"{second.label}: {second.volatilities[second.strikes.index(both)]:.2f}%" in text
    only = next(strike for strike in first.strikes if strike not in second.strikes)
    assert f"{second.label}: no quote used" in hover(view.smile, only)

    view.shown.buttons["term"].click()  # which compares every expiry already
    assert not view.compared.isVisible()
    assert not view.surface.compared_line.visible()
    view.shown.buttons["smile"].click()
    assert view.surface.compared_line.visible()

    build(view, "demo")
    assert view.compared.currentText() == second.label
    view.expiry.setCurrentText(second.label)  # nothing to compare an expiry with itself
    assert not view.surface.compared_line.visible()


def test_errors_replace_the_previous_surface(view: SurfaceView) -> None:
    build(view, "demo")
    build(view, "nope")
    assert "NOPE" in view.header.error.text()
    assert not view.charts.isVisible()
    assert view.expiry.count() == 0
    assert not view.surface.items


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [
        (0, 10, [0, 2, 4, 6, 8, 10]),
        (-0.33, 0.21, [-0.2, 0, 0.2]),
        (17, 18, [17, 17.2, 17.4, 17.6, 17.8, 18]),
    ],
)
def test_nice_ticks(low: float, high: float, expected: list[float]) -> None:
    assert nice_ticks(low, high) == pytest.approx(expected)


def test_triangles_leave_a_hole_around_missing_values() -> None:
    grid = np.ones((3, 3))
    assert len(triangles(grid)) == 8
    grid[0, 0] = np.nan
    faces = triangles(grid)
    assert len(faces) == 6
    assert 0 not in faces


def test_fitted_camera_sees_every_point_and_wastes_no_space() -> None:
    points = np.random.default_rng(1).uniform([-3, -1, -2], [9, 4, 2], (200, 3))
    reach_x, reach_y = 0.4, 0.3
    centre, distance = fit_camera(points, reach_x, reach_y)
    seen = points - centre
    ahead = distance - seen[:, 2]
    across = seen[:, 0] / (ahead * reach_x)
    up = seen[:, 1] / (ahead * reach_y)
    assert np.all(ahead > 0)
    assert max(np.abs(across).max(), np.abs(up).max()) == pytest.approx(1)
    assert across.max() == pytest.approx(-across.min())  # as much room left as right


def camera(view: SurfaceView) -> tuple[float, float]:
    return view.surface.opts["distance"], view.surface.opts["azimuth"]


def test_double_click_undoes_rotating_and_zooming(view: SurfaceView) -> None:
    build(view, "demo")
    plot = view.surface
    before = camera(view)
    centre = plot.rect().center()
    QTest.mousePress(plot, Qt.MouseButton.LeftButton, pos=centre)
    QTest.mouseMove(plot, centre + QPoint(40, 0))
    QTest.mouseRelease(plot, Qt.MouseButton.LeftButton)
    view.resize(view.width() + 100, view.height())  # must not take the camera back
    QTest.qWait(10)
    assert camera(view)[1] != before[1]
    view.resize(view.width() - 100, view.height())
    QTest.qWait(10)
    QTest.mouseDClick(plot, Qt.MouseButton.LeftButton, pos=centre)
    assert camera(view) == pytest.approx(before)


def test_hovering_reads_the_point_in_front() -> None:
    front, behind, elsewhere = [100, 100, 20], [101, 100, 30], [300, 300, 5]
    points = np.array([behind, front, elsewhere], dtype=float)
    assert nearest_visible(points, 101, 100, reach=24) == 1
    assert nearest_visible(points, 290, 300, reach=24) == 2
    assert nearest_visible(points, 200, 200, reach=24) is None


def test_hovering_shows_the_volatility_there(view: SurfaceView) -> None:
    build(view, "demo")
    plot, surface = view.surface, view._state.surface
    assert surface is not None
    row, column = 30, 45
    volatility = surface.volatilities[row][column]
    assert volatility is not None
    index = row * len(surface.log_moneyness) + column
    x, y, _ = plot._on_screen(plot._points[index : index + 1])[0]

    QTest.mouseMove(plot, QPoint(round(x), round(y)))
    QTest.qWait(10)
    assert plot.readout.isVisible()
    text = plot.readout.text()
    shown = float(text.split("%")[0].removeprefix("<b>"))
    assert shown == pytest.approx(volatility, abs=0.3)  # the mouse is on whole pixels
    assert "Strike" in text

    QTest.mouseMove(plot, QPoint(1, 1))
    QTest.qWait(10)
    assert not plot.readout.isVisible()


def test_reloading_keeps_the_chosen_expiry(view: SurfaceView) -> None:
    build(view, "demo")
    view.expiry.setCurrentIndex(1)
    chosen = view.expiry.currentText()
    build(view, "demo")
    assert view.expiry.currentText() == chosen
    assert len(view.smile.curve.getData()[0]) == len(view._state.smiles[1].strikes)


def test_hovering_reads_the_nearest_strike(view: SurfaceView) -> None:
    build(view, "demo")
    QTest.qWait(100)  # until the chart is drawn, its scales are still the old ones
    plot = view.smile
    strikes, volatilities = plot.curve.getData()
    above = QPointF(strikes[1] + 0.1, volatilities.max())  # close in strike, not in height
    QTest.mouseMove(plot.viewport(), plot.getPlotItem().vb.mapViewToScene(above).toPoint())
    QTest.qWait(10)
    assert plot.readout.isVisible()
    assert f"Strike {strikes[1]:,.2f}" in plot.readout.text()
    assert f"{volatilities[1]:.2f}%" in plot.readout.text()

    view.expiry.setCurrentIndex(0)
    assert not plot.readout.isVisible()


def test_chosen_smile_lies_on_the_surface(view: SurfaceView) -> None:
    build(view, "demo")
    plot, surface = view.surface, view._state.surface
    assert surface is not None
    columns = len(surface.log_moneyness)
    for index in (3, 5):
        view.expiry.setCurrentIndex(index)
        assert plot.smile_line.visible()
        line = plot.smile_line.pos
        assert len(line) == len(view._state.smiles[index].strikes)

        # The surface's height along the line, from the grid rows just before and after it.
        grid = plot._points.reshape(-1, columns, 3)
        after = int(np.searchsorted(grid[:, 0, 1], line[0, 1]))
        (near, far), y = grid[after - 1 : after + 1], line[0, 1]
        weight = (y - near[0, 1]) / (far[0, 1] - near[0, 1])
        heights = (1 - weight) * near[:, 2] + weight * far[:, 2]
        gaps = line[:, 2] - np.interp(line[:, 0], near[:, 0], heights)
        gaps = gaps[np.isfinite(gaps)]  # the surface can stop just short of the last strikes
        assert len(gaps) >= 4
        assert gaps == pytest.approx(0.06, abs=0.02)  # lifted slightly, so that it shows

    build(view, "nope")
    assert not plot.smile_line.visible()
