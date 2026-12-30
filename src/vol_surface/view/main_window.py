"""The application's main window."""

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from vol_surface.view.explain_panel import WIDTH, ExplainPanel
from vol_surface.view.explainable_screen import ExplainableScreen
from vol_surface.view.sidebar import Sidebar


class MainWindow(QMainWindow):
    """Shows one screen at a time, chosen from the sidebar, and explains it if asked to."""

    def __init__(self, panel: ExplainPanel | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Volatility Surface Explorer")
        self.resize(1240, 800)
        self.sidebar = Sidebar("Volatility Surface Explorer")
        self.sidebar.selected.connect(self._show_screen)
        self.heading = QLabel()
        self.heading.setObjectName("screenTitle")
        self.screens = QStackedWidget()
        self._titles: list[str] = []
        self.panel = panel
        self._grown = 0  # pixels the window was made wider for the panel
        self.explain = QPushButton("Explain")
        self.explain.setObjectName("explain")
        self.explain.setCheckable(True)
        self.explain.setShortcut("Ctrl+E")
        self.explain.setToolTip(
            self.explain.shortcut().toString(self.explain.shortcut().SequenceFormat.NativeText)
        )
        self.explain.setVisible(panel is not None)
        self.explain.toggled.connect(self._show_panel)

        content = QVBoxLayout()
        content.setContentsMargins(24, 20, 24, 24)
        content.setSpacing(16)
        top = QHBoxLayout()
        top.addWidget(self.heading)
        top.addStretch(1)
        top.addWidget(self.explain)
        content.addLayout(top)
        content.addWidget(self.screens, 1)
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._layout = layout
        layout.addWidget(self.sidebar)
        layout.addLayout(content, 1)
        if panel is not None:
            panel.setVisible(False)
            layout.addWidget(panel)
        self.setCentralWidget(central)

    def add_screen(self, screen: QWidget, title: str, icon: str) -> None:
        """Add a screen. `icon` names a file in the icons folder."""
        layout = screen.layout()
        if layout is not None:  # the window already leaves space around every screen
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(12)
        if isinstance(screen, ExplainableScreen):
            screen.context_changed.connect(self._explain_screen)
        self.screens.addWidget(screen)
        self._titles.append(title)
        self.sidebar.add(title, icon)

    def _show_screen(self, position: int) -> None:
        self.screens.setCurrentIndex(position)
        self.heading.setText(self._titles[position])
        self._explain_screen()

    def _show_panel(self, shown: bool) -> None:
        if self.panel is None:
            return
        before = self.width()  # showing the panel can make the window wider by itself
        self.panel.setVisible(shown)
        self._explain_screen()
        for layout in (self._layout, self.layout()):
            if layout is not None:
                layout.activate()  # or it does not know yet how narrow the window can be
        if shown and not (self.isMaximized() or self.isFullScreen()):
            # Beside the screen and not over it, as far as the display has room.
            display = self.screen().availableGeometry()
            self.resize(min(before + WIDTH, max(before, display.width())), self.height())
            self._grown = self.width() - before
            beyond = self.x() + self.width() - display.right() - 1
            self.move(self.x() - max(0, min(beyond, self.x() - display.x())), self.y())
        elif not shown:
            self.resize(self.width() - self._grown, self.height())
            self._grown = 0

    def _explain_screen(self) -> None:
        screen = self.screens.currentWidget()
        if self.panel is None or not self.explain.isChecked():
            return
        if isinstance(screen, ExplainableScreen):
            self.panel.show_context(screen.context())
