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
    window.add_screen(QLabel("one"), "First")
    window.add_screen(QLabel("two"), "Second", QLabel("second's own"))
    window.show()
    app.processEvents()
    yield window
    window.close()


def shown(window: MainWindow) -> tuple[str, str]:
    screen, tools = window.screens.currentWidget(), window.tools.currentWidget()
    assert isinstance(screen, QLabel)
    assert isinstance(tools, QLabel)
    return screen.text(), tools.text()


def test_opens_on_the_first_screen(window: MainWindow) -> None:
    assert window.isVisible()
    assert window.windowTitle() == "Volatility Surface Explorer"
    assert shown(window) == ("one", "Volatility Surface Explorer")


def test_buttons_switch_screens(window: MainWindow) -> None:
    first, second = window.navigation.findChildren(QPushButton)
    QTest.mouseClick(second, Qt.MouseButton.LeftButton)
    assert shown(window) == ("two", "second's own")
    assert second.isChecked()
    assert not first.isChecked()


def test_clicking_the_selected_screen_keeps_it(window: MainWindow) -> None:
    first, _ = window.navigation.findChildren(QPushButton)
    QTest.mouseClick(first, Qt.MouseButton.LeftButton)
    assert shown(window) == ("one", "Volatility Surface Explorer")
    assert first.isChecked()


def test_buttons_have_shortcuts(window: MainWindow) -> None:
    buttons = window.navigation.findChildren(QPushButton)
    assert [button.shortcut().toString() for button in buttons] == ["Ctrl+1", "Ctrl+2"]


def test_names_stay_in_the_middle(window: MainWindow) -> None:
    middle = window.navigation.geometry().center().x()
    assert abs(middle - window.width() / 2) <= 1


def test_has_no_explain_button_without_a_panel(window: MainWindow) -> None:
    assert not window.explain.isVisible()
