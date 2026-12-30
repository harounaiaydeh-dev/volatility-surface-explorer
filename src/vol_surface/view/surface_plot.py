"""A 3D chart of the volatility surface that can be rotated and zoomed."""

import math
from dataclasses import dataclass

import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from numpy.typing import NDArray
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QFont, QMouseEvent, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import QLabel, QVBoxLayout

from vol_surface.interface_adapters.build_surface.state import SmileState, SurfaceState
from vol_surface.view.readout import Readout
from vol_surface.view.style import (
    BACKGROUND,
    CHOSEN,
    COMPARED,
    LINE,
    MUTED,
    MUTED_STYLE,
    SURFACE_RAMP,
    TEXT,
)

Array = NDArray[np.float64]

_FIELD_OF_VIEW = 40  # degrees, across the width
_LABEL_ROOM = (48, 12)  # pixels at each side, and at the top and bottom, for half a label
_HOVER_REACH = 24  # pixels between the mouse and the nearest point it can read
_HIDDEN_BEHIND = 1.5  # units of depth, on a plot 12 units wide
_LINE_EVERY = 5  # grid steps between the lines drawn on the surface
_LINE_LIFT = np.array([0, 0, 0.03])  # keeps those lines from sinking into it
_NAME_GAP = np.array([0.4, 0, -0.1])  # beside the end of a line, away from the surface
_BELOW = np.array([0, 0, -0.5])


def nice_ticks(low: float, high: float, target: int = 5) -> list[float]:
    """Round numbers from `low` to `high`, spaced by 1, 2 or 5 times a power of ten."""
    rough = (high - low) / target
    power = 10.0 ** math.floor(math.log10(rough))
    step = next(factor * power for factor in (1, 2, 5, 10) if factor * power >= rough * 0.999)
    first, last = math.ceil(low / step - 1e-9), math.floor(high / step + 1e-9)
    return [round(index * step, 10) for index in range(first, last + 1)]


def triangles(volatilities: Array) -> NDArray[np.int64]:
    """Two triangles per grid cell, leaving out cells with a missing corner."""
    rows, columns = volatilities.shape
    index = np.arange(rows * columns).reshape(rows, columns)
    known = np.isfinite(volatilities)
    whole = known[:-1, :-1] & known[1:, :-1] & known[:-1, 1:] & known[1:, 1:]
    a, b = index[:-1, :-1][whole], index[:-1, 1:][whole]
    c, d = index[1:, :-1][whole], index[1:, 1:][whole]
    return np.concatenate([np.column_stack([a, b, c]), np.column_stack([b, d, c])])


@dataclass(frozen=True)
class _Box:
    """Maps data between two corners onto a centred box, so no axis dwarfs the others."""

    low: Array
    high: Array
    size = np.array([12.0, 12.0, 7.0])

    def place(self, points: Array) -> Array:
        return np.asarray((points - self.low) / (self.high - self.low) * self.size - self.size / 2)


def nearest_visible(points: Array, x: float, y: float, reach: float) -> int | None:
    """The index of the point that the mouse at (x, y) is on, if any is within `reach`.

    `points` hold the position on screen and the distance from the camera. Where the
    surface folds behind itself, points clearly further away than the front are ignored.
    """
    away = np.hypot(points[:, 0] - x, points[:, 1] - y)
    near = away <= reach
    if not near.any():
        return None
    front = float(np.min(points[near, 2])) + _HIDDEN_BEHIND
    return int(np.argmin(np.where(near & (points[:, 2] <= front), away, np.inf)))


def fit_camera(points: Array, reach_x: float, reach_y: float) -> tuple[Array, float]:
    """Where to point a camera, and how far back to put it, so that every point just fits.

    `points` are seen from the camera: x to the right, y up and z towards it. It sees
    `reach_x` sideways and `reach_y` up for each unit of distance ahead of it.

    A point fits if it is no further out than the reach at its distance. That is a
    straight-line limit on each side, so the tightest left and right limits together
    give both the distance and the centre. The same goes for the top and bottom.
    """
    centre, distances = np.zeros(3), []
    for axis, reach in enumerate((reach_x, reach_y)):
        far_side = np.max(points[:, axis] + reach * points[:, 2])
        near_side = np.max(-points[:, axis] + reach * points[:, 2])
        centre[axis] = (far_side - near_side) / 2
        distances.append((far_side + near_side) / (2 * reach))
    return centre, float(max(distances))


class SurfacePlot(gl.GLViewWidget):  # type: ignore[misc]
    """Hover to read, drag to rotate, scroll to zoom, double-click for the first view."""

    def __init__(self) -> None:
        super().__init__()
        self._font = QFont(self.font())
        self._font.setPixelSize(13)
        self._bold = QFont(self._font)
        self._bold.setPixelSize(14)
        self._bold.setWeight(QFont.Weight.Bold)
        self._extent = np.zeros((0, 3))  # the points that the first view has to show
        self._sharpness = 1.0
        self._moved = False  # by the user, who then keeps control of the camera
        self._points = np.zeros((0, 3))  # of the surface, NaN where it has a hole
        self._surface: SurfaceState | None = None
        self._box: _Box | None = None
        self.smile_line, self.compared_line = (
            gl.GLLinePlotItem(
                pos=np.zeros((2, 3)),
                color=pg.mkColor(color).getRgbF(),
                antialias=True,
                glOptions="translucent",
            )
            for color in (CHOSEN, COMPARED)
        )
        # The chosen expiry is named at its lowest strike and the other one at its highest,
        # so that the two names stay apart.
        self.smile_name, self.compared_name = (
            gl.GLTextItem(
                color=pg.mkColor(color),
                font=self._bold,
                alignment=side | Qt.AlignmentFlag.AlignVCenter,
                glOptions="additive",
            )
            for color, side in (
                (CHOSEN, Qt.AlignmentFlag.AlignRight),
                (COMPARED, Qt.AlignmentFlag.AlignLeft),
            )
        )
        self.readout = Readout(self)
        self._marker = gl.GLScatterPlotItem(
            pos=np.zeros((1, 3)),
            color=pg.mkColor(TEXT).getRgbF(),
            glOptions="additive",  # drawn over the surface instead of half inside it
        )
        self.setMouseTracking(True)
        self.setBackgroundColor(BACKGROUND)
        self.opts["fov"] = _FIELD_OF_VIEW
        # In the corner that the floor leaves empty.
        hint = QLabel("Drag to rotate<br>Scroll to zoom<br>Double-click to reset")
        hint.setStyleSheet(f"{MUTED_STYLE} font-size: 13px;")
        hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        corner = QVBoxLayout(self)
        corner.setContentsMargins(0, 0, 0, 0)
        corner.addWidget(hint, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft)
        self.setMinimumSize(320, 300)
        self.reset_view()

    def reset_view(self) -> None:
        self._moved = False
        self.setCameraPosition(elevation=22, azimuth=-55)
        self._fit()

    def _fit(self) -> None:
        if not len(self._extent) or not self.width() or not self.height():
            return
        self.setCameraPosition(pos=pg.Vector(0, 0, 0), distance=0)
        matrix = np.array(self.viewMatrix().copyDataTo()).reshape(4, 4)[:3, :3]
        reach = math.tan(math.radians(_FIELD_OF_VIEW) / 2)
        centre, distance = fit_camera(
            self._extent @ matrix.T,
            reach * max(1 - 2 * _LABEL_ROOM[0] / self.width(), 0.2),
            reach * max(self.height() - 2 * _LABEL_ROOM[1], 50) / self.width(),
        )
        self.setCameraPosition(pos=pg.Vector(*(matrix.T @ centre)), distance=distance)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if not self._moved:
            self._fit()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        super().mouseMoveEvent(event)
        if event.buttons() == Qt.MouseButton.NoButton:
            self._read(event.position().x(), event.position().y())
        else:
            self._moved = True
            self._stop_reading()

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._stop_reading()

    def wheelEvent(self, event: QWheelEvent) -> None:
        super().wheelEvent(event)
        self._moved = True
        self._stop_reading()

    def mouseDoubleClickEvent(self, _: QMouseEvent) -> None:
        self.reset_view()

    def _on_screen(self, points: Array) -> Array:
        """Each point's position on the widget in pixels, and its distance from the camera."""
        viewport = (0, 0, self.width(), self.height())
        matrix = self.projectionMatrix(viewport, viewport) * self.viewMatrix()
        full = np.array(matrix.copyDataTo()).reshape(4, 4)
        x, y, _, depth = full @ np.vstack([points.T, np.ones(len(points))])
        return np.column_stack(
            [(1 + x / depth) * self.width() / 2, (1 - y / depth) * self.height() / 2, depth]
        )

    def _read(self, x: float, y: float) -> None:
        """Say what the surface is worth under the mouse."""
        known = np.flatnonzero(np.isfinite(self._points[:, 2]))
        if self._surface is None or not len(known):
            return
        screen = self._on_screen(self._points[known])
        found = nearest_visible(screen, x, y, _HOVER_REACH)
        if found is None:
            self._stop_reading()
            return
        row, column = divmod(int(known[found]), len(self._surface.log_moneyness))
        self._marker.setData(pos=self._points[known[found]][None] + _LINE_LIFT)
        self._marker.setVisible(True)
        self.readout.show_at(
            QPoint(round(screen[found, 0]), round(screen[found, 1])),
            f"{self._surface.volatilities[row][column]:.1f}% volatility",
            f"Strike {self._surface.strikes[row][column]:,.2f}",
            f"{self._surface.years[row]:.2f} years to expiry",
        )

    def _stop_reading(self) -> None:
        self.readout.hide()
        self._marker.setVisible(False)

    def clear_surface(self) -> None:
        self.clear()
        for item in (self.smile_line, self.compared_line, self.smile_name, self.compared_name):
            item.setVisible(False)
        self._stop_reading()
        self._extent = np.zeros((0, 3))
        self._points = np.zeros((0, 3))
        self._surface = None
        self._box = None

    def show_surface(self, surface: SurfaceState) -> None:
        self.clear_surface()
        # OpenGL counts the pixels of the screen, and a sharp one has several to each of Qt's.
        self._sharpness = self.devicePixelRatioF()
        for wide in (self.smile_line, self.compared_line):
            wide.setData(width=3 * self._sharpness)
        self._marker.setData(size=10 * self._sharpness)
        x = np.array(surface.log_moneyness)
        y = np.array(surface.years)
        z = np.array(surface.volatilities, dtype=np.float64)  # None becomes NaN

        bottom = float(np.nanmin(z))
        top = max(float(np.nanmax(z)), bottom + 1)  # a flat surface still needs an axis
        ticks = nice_ticks(bottom, top)
        step = ticks[1] - ticks[0]
        box = _Box(
            low=np.array([x[0], y[0], step * math.floor(bottom / step)]),
            high=np.array([x[-1], y[-1], step * math.ceil(top / step)]),
        )
        self._box = box
        self._add_axes(box)

        grid_x, grid_y = np.meshgrid(x, y)
        points = box.place(np.stack([grid_x, grid_y, z], axis=-1))
        self._points = points.reshape(-1, 3)
        self._extent = np.vstack([self._extent, self._points[np.isfinite(self._points[:, 2])]])
        if not self._moved:
            self._fit()
        self._surface = surface
        ramp = pg.ColorMap(None, [pg.mkColor(color) for color in SURFACE_RAMP])
        height = np.nan_to_num((z.ravel() - bottom) / (top - bottom))
        self.addItem(
            gl.GLMeshItem(
                vertexes=np.nan_to_num(points.reshape(-1, 3)),
                faces=triangles(z),
                vertexColors=ramp.map(height, mode="float"),
                smooth=False,
                glOptions="opaque",
            )
        )
        for line in (*points[::_LINE_EVERY], *points.swapaxes(0, 1)[::_LINE_EVERY]):
            known = line[np.isfinite(line[:, 2])]
            if len(known) > 1:
                self._add_line(known + _LINE_LIFT, BACKGROUND, 0.5)
        for item in (
            self.compared_line,
            self.smile_line,
            self.compared_name,
            self.smile_name,
            self._marker,
        ):
            self.addItem(item)

    def show_smile(self, smile: SmileState, compared: SmileState | None = None) -> None:
        """Mark where the smile runs across the surface, and another to compare it with."""
        self._place(self.smile_line, self.smile_name, 0, smile)
        self._place(self.compared_line, self.compared_name, -1, compared)

    def _place(
        self, line: gl.GLLinePlotItem, name: gl.GLTextItem, end: int, smile: SmileState | None
    ) -> None:
        for item in (line, name):
            item.setVisible(smile is not None and self._box is not None)
        if smile is None or self._box is None:
            return
        points = np.column_stack(
            [smile.log_moneyness, np.full(len(smile.strikes), smile.years), smile.volatilities]
        )
        placed = self._box.place(points) + 2 * _LINE_LIFT
        line.setData(pos=placed)
        name.setData(
            pos=placed[end] + (-_NAME_GAP if end == 0 else _NAME_GAP + _BELOW), text=smile.label
        )

    def _add_axes(self, box: _Box) -> None:
        """A line along each side of the floor, and dots with labels for the values.

        Nothing closes off the back, so that the surface is not shown inside a cage.
        """
        (x0, y0, z0), (x1, y1, z1) = box.low, box.high

        self._add_line(box.place(np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0)])), LINE)
        # Percentages are easier to read than logarithms, and end up at the same places.
        for percent in nice_ticks(100 * math.exp(x0), 100 * math.exp(x1)):
            x = math.log(percent / 100)
            self._add_mark(box, (x, y0, z0), (0, -0.8, -0.3), f"{percent:g}%")
        for y in nice_ticks(y0, y1):
            self._add_mark(box, (x1, y, z0), (0.8, 0, -0.3), f"{y:g}")
        for z in nice_ticks(z0, z1):
            self._add_mark(box, (x0, y0, z), (-0.7, -0.4, 0), f"{z:g}%")

        middle_x, middle_y = 0.45 * x0 + 0.55 * x1, (y0 + y1) / 2
        self._add_text(box, (middle_x, y0, z0), (0, -2.4, -1.0), "Strike, % of forward price")
        self._add_text(box, (x1, middle_y, z0), (2.0, 0, -0.9), "Years to expiry")
        self._add_text(box, (x0, y0, z1), (-0.7, -0.4, 0.8), "Volatility")

    def _add_mark(
        self,
        box: _Box,
        place: tuple[float, float, float],
        offset: tuple[float, float, float],
        text: str,
    ) -> None:
        """A dot at the place, and a label a little away from it."""
        dot = box.place(np.array([place]))
        self._extent = np.vstack([self._extent, dot])
        self.addItem(
            gl.GLScatterPlotItem(
                pos=dot,
                color=pg.mkColor(MUTED).getRgbF(),
                size=6 * self._sharpness,
                glOptions="translucent",
            )
        )
        self._add_text(box, place, offset, text)

    def _add_line(self, points: Array, color: str, opacity: float = 1.0) -> None:
        red, green, blue, _ = pg.mkColor(color).getRgbF()
        self.addItem(
            gl.GLLinePlotItem(
                pos=points,
                color=(red, green, blue, opacity),
                width=self._sharpness,
                antialias=True,
                glOptions="translucent",
            )
        )

    def _add_text(
        self,
        box: _Box,
        anchor: tuple[float, float, float],
        offset: tuple[float, float, float],
        text: str,
    ) -> None:
        position = box.place(np.array(anchor)) + offset
        self._extent = np.vstack([self._extent, position])
        self.addItem(
            gl.GLTextItem(
                pos=position,
                text=text,
                color=pg.mkColor(MUTED),
                font=self._font,
                alignment=Qt.AlignmentFlag.AlignCenter,
                glOptions="translucent",
            )
        )
