from PySide6.QtWidgets import QApplication

from vol_surface.view.main_window import MainWindow


def test_main_window_opens() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    app.processEvents()

    assert window.isVisible()
    assert window.windowTitle() == "Volatility Surface Explorer"
    window.close()
