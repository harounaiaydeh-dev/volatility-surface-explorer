"""A 3D chart of the volatility surface that can be rotated and zoomed."""

import math
from dataclasses import dataclass

import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from numpy.typing import NDArray
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from vol_surface.interface_adapters.build_surface.state import SurfaceState
from vol_surface.view.style import chart_colors

Array = NDArray[np.float64]

_LINE_EVERY = 5  # grid steps between the lines drawn on the surface
_LINE_LIFT = np.array([0, 0, 0.03])  # keeps those lines from sinking into it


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


class SurfacePlot(gl.GLViewWidget):  # type: ignore[misc]
    def __init__(self) -> None:
        super().__init__()
        self._colors = chart_colors()
        self._font = QFont(self.font())
        self._font.setPointSize(9)
        self.setBackgroundColor(self._colors.background)
        self.setCameraPosition(distance=21, elevation=22, azimuth=-55)

    def clear_surface(self) -> None:
        self.clear()

    def show_surface(self, surface: SurfaceState) -> None:
        self.clear()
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
        self._add_axes(box)

        grid_x, grid_y = np.meshgrid(x, y)
        points = box.place(np.stack([grid_x, grid_y, z], axis=-1))
        ramp = pg.ColorMap(None, [pg.mkColor(color) for color in self._colors.ramp])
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
                self._add_line(known + _LINE_LIFT, self._colors.background, 0.5)

    def _add_axes(self, box: _Box) -> None:
        """Grid lines on the floor and the two back walls, with tick labels and titles."""
        (x0, y0, z0), (x1, y1, z1) = box.low, box.high

        for x in nice_ticks(x0, x1):
            self._add_grid_line(box, [(x, y0, z0), (x, y1, z0), (x, y1, z1)])
            self._add_text(box, (x, y0, z0), (0, -0.8, -0.3), f"{x:g}")
        for y in nice_ticks(y0, y1):
            self._add_grid_line(box, [(x1, y, z0), (x0, y, z0), (x0, y, z1)])
            self._add_text(box, (x1, y, z0), (0.8, 0, -0.3), f"{y:g}")
        for z in nice_ticks(z0, z1):
            self._add_grid_line(box, [(x0, y0, z), (x0, y1, z), (x1, y1, z)])
            self._add_text(box, (x0, y0, z), (-0.7, -0.4, 0), f"{z:g}%")

        middle_x, middle_y = (x0 + x1) / 2, (y0 + y1) / 2
        self._add_text(box, (middle_x, y0, z0), (0, -2.0, -0.9), "Log-moneyness, ln(K/F)")
        self._add_text(box, (x1, middle_y, z0), (2.0, 0, -0.9), "Years to expiry")
        self._add_text(box, (x0, y0, z1), (0, 0, 0.8), "Implied volatility")

    def _add_grid_line(self, box: _Box, corners: list[tuple[float, float, float]]) -> None:
        self._add_line(box.place(np.array(corners)), self._colors.axis)

    def _add_line(self, points: Array, color: str, opacity: float = 1.0) -> None:
        red, green, blue, _ = pg.mkColor(color).getRgbF()
        self.addItem(
            gl.GLLinePlotItem(
                pos=points,
                color=(red, green, blue, opacity),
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
        self.addItem(
            gl.GLTextItem(
                pos=position,
                text=text,
                color=pg.mkColor(self._colors.text),
                font=self._font,
                alignment=Qt.AlignmentFlag.AlignCenter,
                glOptions="translucent",
            )
        )
