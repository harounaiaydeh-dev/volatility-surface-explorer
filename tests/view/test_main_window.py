from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from vol_surface.view.main_window import MainWindow


@pytest.fixture
def window() -> Iterator[MainWindow]:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.add_screen(QLabel("one"), "First", "pricing")
    window.add_screen(QLabel("two"), "Second", "chain")
    window.show()
    app.processEvents()
    yield window
    window.close()


def shown(window: MainWindow) -> tuple[str, str]:
    screen = window.screens.currentWidget()
    assert isinstance(screen, QLabel)
    return window.heading.text(), screen.text()


def test_opens_on_the_first_screen(window: MainWindow) -> None:
    assert window.isVisible()
    assert window.windowTitle() == "Volatility Surface Explorer"
    assert shown(window) == ("First", "one")


def test_sidebar_switches_screens(window: MainWindow) -> None:
    first, second = window.sidebar.findChildren(QPushButton)
    QTest.mouseClick(second, Qt.MouseButton.LeftButton)
    assert shown(window) == ("Second", "two")
    assert second.isChecked()
    assert not first.isChecked()


def test_clicking_the_selected_screen_keeps_it(window: MainWindow) -> None:
    first, _ = window.sidebar.findChildren(QPushButton)
    QTest.mouseClick(first, Qt.MouseButton.LeftButton)
    assert shown(window) == ("First", "one")
    assert first.isChecked()


def test_buttons_have_icons_and_shortcuts(window: MainWindow) -> None:
    buttons = window.sidebar.findChildren(QPushButton)
    assert [button.shortcut().toString() for button in buttons] == ["Ctrl+1", "Ctrl+2"]
    assert not any(button.icon().isNull() for button in buttons)


def test_has_no_explain_button_without_a_panel(window: MainWindow) -> None:
    assert not window.explain.isVisible()
