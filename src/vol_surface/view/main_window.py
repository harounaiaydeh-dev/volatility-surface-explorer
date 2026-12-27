"""The application's main window."""

from PySide6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from vol_surface.view.sidebar import Sidebar


class MainWindow(QMainWindow):
    """Shows one screen at a time, chosen from the sidebar."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Volatility Surface Explorer")
        self.resize(1240, 800)
        self.sidebar = Sidebar("Volatility Surface Explorer")
        self.sidebar.selected.connect(self._show_screen)
        self.heading = QLabel()
        self.heading.setObjectName("screenTitle")
        self.screens = QStackedWidget()
        self._titles: list[str] = []

        content = QVBoxLayout()
        content.setContentsMargins(24, 20, 24, 24)
        content.setSpacing(16)
        content.addWidget(self.heading)
        content.addWidget(self.screens, 1)
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        layout.addLayout(content, 1)
        self.setCentralWidget(central)

    def add_screen(self, screen: QWidget, title: str, icon: str) -> None:
        """Add a screen. `icon` names a file in the icons folder."""
        layout = screen.layout()
        if layout is not None:  # the window already leaves space around every screen
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(12)
        self.screens.addWidget(screen)
        self._titles.append(title)
        self.sidebar.add(title, icon)

    def _show_screen(self, position: int) -> None:
        self.screens.setCurrentIndex(position)
        self.heading.setText(self._titles[position])
