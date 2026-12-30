import pytest
from PySide6.QtGui import QColor, QFont, QFontInfo, QFontMetrics
from PySide6.QtWidgets import QApplication

from vol_surface.view import style


def luminance(color: str) -> float:
    """Relative luminance, as WCAG defines it."""
    channels = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in QColor(color).getRgbF()[:3]
    ]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(first: str, second: str) -> float:
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("background", [style.BACKGROUND, style.RAISED])
@pytest.mark.parametrize("text", [style.TEXT, style.MUTED, style.ERROR, style.WARNING])
def test_text_is_readable(text: str, background: str) -> None:
    assert contrast(text, background) >= 4.5


def test_surface_gets_lighter_with_volatility() -> None:
    ramp = [luminance(color) for color in style.SURFACE_RAMP]
    assert ramp == sorted(ramp)
    assert contrast(style.SURFACE_RAMP[0], style.BACKGROUND) >= 2  # the low end stays visible


@pytest.mark.parametrize("mark", [style.LINE, style.ACCENT, style.CHOSEN, style.COMPARED])
def test_marks_stand_out(mark: str) -> None:
    assert contrast(mark, style.BACKGROUND) >= 3  # what WCAG asks of anything but text


@pytest.mark.parametrize("weight", [QFont.Weight.Normal, QFont.Weight.Medium, QFont.Weight.Bold])
def test_typeface_comes_with_the_app(weight: QFont.Weight) -> None:
    app = QApplication.instance() or QApplication([])
    font = style.load_typeface()
    font.setWeight(weight)
    assert QFontInfo(font).family() == style.TYPEFACE
    digits = {QFontMetrics(font).horizontalAdvance(digit * 10) for digit in "0123456789"}
    assert len(digits) == 1  # numbers line up below each other
    app.processEvents()
