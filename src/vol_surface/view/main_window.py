"""The application's main window."""

from PySide6.QtWidgets import QMainWindow, QTabWidget


class MainWindow(QMainWindow):
    """Holds one tab per screen. Screens are added as they are built."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Volatility Surface Explorer")
        self.resize(1100, 750)
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
