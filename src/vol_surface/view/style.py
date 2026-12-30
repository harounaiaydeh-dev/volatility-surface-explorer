"""The application's look: colours, typeface, stylesheet and small helpers for the screens."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QLabel

ICONS = Path(__file__).parent / "icons"
FONTS = Path(__file__).parent / "fonts"

TYPEFACE = "Instrument Sans"
TEXT_SIZE = 15  # pixels

SIDEBAR = "#0d0f14"
BACKGROUND = "#12151b"
CARD = "#1b1f27"
FIELD = "#252a34"
BORDER = "#323947"
TEXT = "#e9ecf1"
MUTED = "#98a1b0"
ACCENT = "#45c3aa"
ACCENT_HOVER = "#62d3bc"
ON_ACCENT = "#08211c"  # text on top of the accent colour
ERROR = "#f0787a"
SMILE = "#f5b352"  # the chosen expiry, on every chart
COMPARED = "#4f93ee"  # the expiry it is compared with
CALLS = "#27a68f"  # these two stay apart for colour-blind readers too
PUTS = "#8f8cf0"
BUY = "#4f93ee"  # so do these
SELL = "#e07b39"

ITEM_PADDING_X, ITEM_PADDING_Y = 12, 10  # of a list item, in pixels

# Low to high volatility. One hue, so that height alone decides the colour.
SURFACE_RAMP = ("#177564", "#1d8d79", "#27a68f", "#45c3aa", "#84dac7", "#c2efe4")

ERROR_STYLE = f"color: {ERROR};"
MUTED_STYLE = f"color: {MUTED};"
WARNING_STYLE = f"color: {SMILE};"

NO_VALUE = "\N{EN DASH}"  # stands in for a number that could not be worked out

_STYLESHEET = f"""
QWidget {{ color: {TEXT}; font-size: {TEXT_SIZE}px; }}
QMainWindow, QStackedWidget {{ background: {BACKGROUND}; }}
QLabel {{ background: transparent; }}

QFrame#card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QLabel#cardTitle, QLabel#sectionTitle {{ font-size: 18px; font-weight: 600; }}

QFrame#sidebar {{ background: {SIDEBAR}; border: none; border-right: 1px solid {BORDER}; }}
QFrame#explainPanel {{
    background: {SIDEBAR};
    border: none;
    border-left: 1px solid {BORDER};
}}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QLabel#question {{ background: {FIELD}; border-radius: 8px; padding: 8px 12px; }}
QPushButton#explain {{
    background: {CARD};
    color: {TEXT};
    border-color: {BORDER};
    font-weight: 500;
}}
QPushButton#explain:hover {{ border-color: {MUTED}; }}
QPushButton#explain:focus {{ border-color: {TEXT}; }}
QPushButton#explain:checked {{ color: {ACCENT}; border-color: {ACCENT}; }}
QLabel#appTitle {{ font-size: 15px; font-weight: 700; padding: 0 12px; }}
QLabel#screenTitle {{ font-size: 24px; font-weight: 600; }}

QLineEdit, QComboBox {{
    background: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 0 12px;
    min-height: 34px;
    selection-background-color: {ACCENT};
    selection-color: {ON_ACCENT};
}}
QLineEdit:hover, QComboBox:hover {{ border-color: {MUTED}; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QLineEdit[invalid="true"] {{ border-color: {ERROR}; }}
QComboBox::drop-down {{ border: none; width: 32px; }}
QComboBox::down-arrow {{
    image: url("{(ICONS / "chevron.svg").as_posix()}");
    width: 14px;
    height: 14px;
}}
QComboBox QAbstractItemView {{
    background: {FIELD};
    border: 1px solid {BORDER};
    outline: none;
    selection-background-color: {ACCENT};
    selection-color: {ON_ACCENT};
}}

QPushButton {{
    background: {ACCENT};
    color: {ON_ACCENT};
    border: 1px solid {ACCENT};
    border-radius: 8px;
    padding: 0 18px;
    min-height: 34px;
    font-weight: 600;
}}
QPushButton:hover {{ background: {ACCENT_HOVER}; }}
QPushButton:focus {{ border-color: {TEXT}; }}
QPushButton:disabled {{ background: {FIELD}; border-color: {BORDER}; color: {MUTED}; }}

QPushButton#navigation {{
    background: transparent;
    color: {MUTED};
    border-color: transparent;
    padding: 0 12px;
    min-height: 38px;
    text-align: left;
    font-weight: 500;
}}
QPushButton#navigation:hover {{ background: {CARD}; color: {TEXT}; }}
QPushButton#navigation:checked {{ background: {FIELD}; color: {TEXT}; }}
QPushButton#navigation:focus {{ border-color: {MUTED}; }}

QFrame#segments {{ background: {FIELD}; border: 1px solid {BORDER}; border-radius: 8px; }}
QPushButton#segment {{
    background: transparent;
    color: {MUTED};
    border-color: transparent;
    border-radius: 6px;
    padding: 0 12px;
    min-height: 26px;
}}
QPushButton#segment:hover {{ color: {TEXT}; }}
QPushButton#segment:checked {{ background: {BORDER}; color: {ACCENT}; }}
QPushButton#segment:focus {{ border-color: {TEXT}; }}

QTableWidget {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 12px;
    outline: none;
    selection-background-color: {FIELD};
    selection-color: {TEXT};
}}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: transparent;
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 10px 15px;
}}
QHeaderView::section:hover {{ color: {TEXT}; }}
QHeaderView::up-arrow, QHeaderView::down-arrow {{
    subcontrol-origin: border;
    subcontrol-position: top center;
    width: 11px;
    height: 11px;
}}
QHeaderView::up-arrow {{ image: url("{(ICONS / "sort-up.svg").as_posix()}"); }}
QHeaderView::down-arrow {{ image: url("{(ICONS / "sort-down.svg").as_posix()}"); }}
QTableWidget::item {{ padding: 0 12px; border-bottom: 1px solid {FIELD}; }}

QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{
    border: 1px solid transparent;
    border-radius: 8px;
    padding: {ITEM_PADDING_Y}px {ITEM_PADDING_X}px;
    color: {MUTED};
}}
QListWidget::item:hover {{ color: {TEXT}; }}
QListWidget::item:selected {{ background: {FIELD}; color: {TEXT}; }}
QListWidget:focus::item:selected {{ border-color: {MUTED}; }}

QScrollBar:vertical {{ background: transparent; width: 12px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; }}
QScrollBar::handle {{ background: {BORDER}; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 32px; }}
QScrollBar::handle:horizontal {{ min-width: 32px; }}
QScrollBar::handle:hover {{ background: {MUTED}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QSplitter::handle {{ background: transparent; }}
QLabel#readout {{
    background: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 10px;
}}
QToolTip {{ background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; }}
"""


def apply_theme(app: QApplication) -> None:
    """Dark on every system, whatever its own theme is."""
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)  # for the title bar
    app.setStyle("Fusion")  # the native styles ignore parts of a stylesheet
    app.setFont(load_typeface())
    palette = app.palette()
    for role, color in (
        (QPalette.ColorRole.Window, BACKGROUND),
        (QPalette.ColorRole.Base, CARD),
        (QPalette.ColorRole.Button, FIELD),
        (QPalette.ColorRole.ButtonText, TEXT),
        (QPalette.ColorRole.Text, TEXT),
        (QPalette.ColorRole.WindowText, TEXT),
        (QPalette.ColorRole.PlaceholderText, MUTED),
        (QPalette.ColorRole.Highlight, ACCENT),
        (QPalette.ColorRole.HighlightedText, ON_ACCENT),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(_STYLESHEET)


def load_typeface() -> QFont:
    """The app brings its own typeface, so that it looks the same on every computer."""
    for file in sorted(FONTS.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(file))
    font = QFont(TYPEFACE)
    font.setPixelSize(TEXT_SIZE)
    # Digits of equal width, so that a number does not shift about while it changes.
    font.setFeature(QFont.Tag("tnum"), 1)
    return font


def show_text(label: QLabel, text: str) -> None:
    """Show the text, or hide the label if there is none."""
    label.setText(text)
    label.setVisible(bool(text))
