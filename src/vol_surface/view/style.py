"""The application's look: colours, typeface, stylesheet and small helpers for the screens."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QLabel

ICONS = Path(__file__).parent / "icons"
FONTS = Path(__file__).parent / "fonts"

TYPEFACE = "Instrument Sans"
TEXT_SIZE = 15  # pixels

BACKGROUND = "#0b0b0c"  # of everything. What belongs together is held together by space alone
RAISED = "#1e1d1b"  # what lies on top of something else, such as a list that drops down
LINE = "#6b6762"  # around or below what can be used
FAINT = "#33312e"  # lines that only guide the eye
TEXT = "#f6f3ee"
MUTED = "#aaa6a0"
ACCENT = "#f58a35"
ERROR = "#ff7d7d"
WARNING = "#ffc76b"
CHOSEN = "#ffffff"  # the chosen expiry, on every chart
COMPARED = "#8aa9ff"  # the expiry it is compared with
CALLS, PUTS = "#f58a35", "#8aa9ff"  # these stay apart for colour-blind readers too
SELL, BUY = CALLS, PUTS

# Low to high volatility, like metal that heats up. Always lighter, so that the order shows
# without telling the hues apart.
SURFACE_RAMP = ("#8a2413", "#b5321a", "#d94d1e", "#f7913a", "#ffdc96")

ERROR_STYLE = f"color: {ERROR};"
MUTED_STYLE = f"color: {MUTED};"
WARNING_STYLE = f"color: {WARNING};"

NO_VALUE = "\N{EN DASH}"  # stands in for a number that could not be worked out

_STYLESHEET = f"""
QWidget {{ color: {TEXT}; font-size: {TEXT_SIZE}px; }}
QMainWindow, QStackedWidget {{ background: {BACKGROUND}; }}
QLabel {{ background: transparent; }}
QLabel#appTitle, QLabel#cardTitle, QLabel#sectionTitle {{ font-size: 18px; font-weight: 600; }}
QLabel#finding {{ font-size: 28px; font-weight: 600; }}
QLabel#startTitle {{ font-size: 40px; font-weight: 600; }}
QLabel#startText {{ font-size: 18px; color: {MUTED}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QLabel#question {{ font-weight: 600; }}

QLineEdit {{
    background: transparent;
    border: none;
    border-bottom: 2px solid {LINE};
    min-height: 32px;
    font-size: 21px;
    font-weight: 600;
    selection-background-color: {ACCENT};
    selection-color: {BACKGROUND};
}}
QLineEdit:hover {{ border-color: {MUTED}; }}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QLineEdit[invalid="true"] {{ border-color: {ERROR}; }}
QLineEdit#ticker {{ font-size: 24px; font-weight: 700; }}
QLineEdit#sentence {{ font-size: {TEXT_SIZE}px; font-weight: 400; }}

QComboBox {{
    background: transparent;
    border: 1px solid {LINE};
    border-radius: 17px;
    padding: 0 16px;
    min-height: 32px;
    font-weight: 600;
}}
QComboBox:hover {{ border-color: {MUTED}; }}
QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 32px; }}
QComboBox::down-arrow {{
    image: url("{(ICONS / "chevron.svg").as_posix()}");
    width: 14px;
    height: 14px;
}}
QComboBox QAbstractItemView {{
    background: {RAISED};
    border: 1px solid {LINE};
    outline: none;
    selection-background-color: {TEXT};
    selection-color: {BACKGROUND};
}}

QPushButton {{
    background: transparent;
    color: {TEXT};
    border: 1px solid {LINE};
    border-radius: 17px;
    padding: 0 18px;
    min-height: 32px;
    font-weight: 600;
}}
QPushButton:hover {{ border-color: {TEXT}; }}
QPushButton:checked, QPushButton#main {{
    background: {TEXT};
    color: {BACKGROUND};
    border: 2px solid {TEXT};
    padding: 0 17px;
    min-height: 30px;
}}
QPushButton:focus, QPushButton#main:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled, QPushButton#main:disabled {{
    background: transparent;
    border-color: {FAINT};
    color: {MUTED};
}}

QPushButton#link {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 0 4px;
    margin-left: -5px;
    min-height: 28px;
    font-weight: 400;
    text-align: left;
    text-decoration: underline;
}}
QPushButton#link:hover {{ color: {ACCENT}; }}
QPushButton#link:focus {{ border-color: {ACCENT}; }}

QPushButton#navigation {{
    background: transparent;
    color: {MUTED};
    border: 1px solid transparent;
    padding: 0 14px;
    min-height: 38px;
    font-size: 17px;
}}
QPushButton#navigation:hover, QPushButton#navigation:checked {{ color: {TEXT}; }}
QPushButton#navigation:focus {{ border-color: {ACCENT}; }}

QTableWidget {{
    background: transparent;
    border: none;
    outline: none;
    selection-background-color: {RAISED};
    selection-color: {TEXT};
}}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: transparent;
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {LINE};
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
QTableWidget::item {{ padding: 0 12px; border-bottom: 1px solid {RAISED}; }}

QListWidget {{ background: transparent; border: none; outline: none; }}

QScrollBar:vertical {{ background: transparent; width: 12px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; }}
QScrollBar::handle {{ background: {LINE}; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 32px; }}
QScrollBar::handle:horizontal {{ min-width: 32px; }}
QScrollBar::handle:hover {{ background: {MUTED}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QSplitter::handle {{ background: transparent; }}
QLabel#readout {{ background: {RAISED}; border-radius: 12px; padding: 8px 12px; }}
QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; padding: 6px; }}
"""


def apply_theme(app: QApplication) -> None:
    """Dark on every system, whatever its own theme is."""
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)  # for the title bar
    app.setStyle("Fusion")  # the native styles ignore parts of a stylesheet
    app.setFont(load_typeface())
    palette = app.palette()
    for role, color in (
        (QPalette.ColorRole.Window, BACKGROUND),
        (QPalette.ColorRole.Base, BACKGROUND),
        (QPalette.ColorRole.Button, RAISED),
        (QPalette.ColorRole.ButtonText, TEXT),
        (QPalette.ColorRole.Text, TEXT),
        (QPalette.ColorRole.WindowText, TEXT),
        (QPalette.ColorRole.PlaceholderText, MUTED),
        (QPalette.ColorRole.Highlight, ACCENT),
        (QPalette.ColorRole.HighlightedText, BACKGROUND),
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
