"""Colours and small helpers shared by the screens."""

from dataclasses import dataclass

from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QLabel

ERROR_STYLE = "color: #d64545;"


def show_text(label: QLabel, text: str) -> None:
    """Show the text, or hide the label if there is none."""
    label.setText(text)
    label.setVisible(bool(text))


@dataclass(frozen=True, slots=True)
class ChartColors:
    background: str
    text: str
    grid: str
    axis: str
    line: str
    ramp: tuple[str, ...]  # low to high; the low end is nearest the background


LIGHT = ChartColors(
    background="#ffffff",
    text="#666666",
    grid="#e7e7e7",
    axis="#c2c2c2",
    line="#257de0",
    ramp=("#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0e3d7e"),
)
DARK = ChartColors(
    background="#191919",
    text="#9c9c9c",
    grid="#303030",
    axis="#474747",
    line="#338ced",
    ramp=("#1757ac", "#2370cd", "#338ced", "#6aabf1", "#9dc8f7", "#cce3fd"),
)


def chart_colors() -> ChartColors:
    """The colours that suit the system's light or dark theme."""
    window = QApplication.palette().color(QPalette.ColorRole.Window)
    return DARK if window.lightness() < 128 else LIGHT
