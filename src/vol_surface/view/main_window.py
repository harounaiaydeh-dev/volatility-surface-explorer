"""The application's main window."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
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
from vol_surface.view.navigation import Navigation

MARGIN = 32  # pixels on either side of the window


class MainWindow(QMainWindow):
    """Shows one screen at a time, chosen along the top, and explains it if asked to."""

    def __init__(self, panel: ExplainPanel | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Volatility Surface Explorer")
        self.resize(1240, 800)
        self.navigation = Navigation()
        self.navigation.selected.connect(self._show_screen)
        self.tools = QStackedWidget()  # what belongs to the shown screen, at the top left
        self.screens = QStackedWidget()
        self.panel = panel
        self._grown = 0  # pixels the window was made wider for the panel
        self.explain = QPushButton("Explain")
        self.explain.setCheckable(True)
        self.explain.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # a click needs no focus ring
        self.explain.setShortcut("Ctrl+E")
        self.explain.setToolTip(
            self.explain.shortcut().toString(self.explain.shortcut().SequenceFormat.NativeText)
        )
        policy = self.explain.sizePolicy()
        policy.setRetainSizeWhenHidden(True)  # or the names would not be in the middle
        self.explain.setSizePolicy(policy)
        self.explain.setVisible(panel is not None)
        self.explain.toggled.connect(self._show_panel)

        top = QGridLayout()
        top.setContentsMargins(MARGIN, 0, MARGIN, 0)
        top.addWidget(self.tools, 0, 0)
        top.addWidget(self.navigation, 0, 1)
        top.addWidget(self.explain, 0, 2, Qt.AlignmentFlag.AlignRight)
        for side in (0, 2):  # equally wide, which keeps the names in the middle
            top.setColumnStretch(side, 1)
        content = QVBoxLayout()
        content.setContentsMargins(MARGIN, 0, MARGIN, 0)
        content.addWidget(self.screens)
        self._row = QHBoxLayout()
        self._row.setSpacing(0)
        self._row.addLayout(content, 1)
        if panel is not None:
            panel.setVisible(False)
            self._row.addWidget(panel)
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 16, 0, 24)
        layout.setSpacing(20)
        layout.addLayout(top)
        layout.addLayout(self._row, 1)
        self.setCentralWidget(central)

    def add_screen(self, screen: QWidget, title: str, tools: QWidget | None = None) -> None:
        """Add a screen. Without `tools`, the top left shows the name of the app."""
        layout = screen.layout()
        if layout is not None:  # the window already leaves space around every screen
            layout.setContentsMargins(0, 0, 0, 0)
        if isinstance(screen, ExplainableScreen):
            screen.context_changed.connect(self._explain_screen)
        if tools is None:
            tools = QLabel(self.windowTitle())
            tools.setObjectName("appTitle")
        self.screens.addWidget(screen)
        self.tools.addWidget(tools)
        self.navigation.add(title)

    def _show_screen(self, position: int) -> None:
        self.screens.setCurrentIndex(position)
        self.tools.setCurrentIndex(position)
        self._explain_screen()

    def _show_panel(self, shown: bool) -> None:
        if self.panel is None:
            return
        before = self.width()  # showing the panel can make the window wider by itself
        self.panel.setVisible(shown)
        self._explain_screen()
        for layout in (self._row, self.layout()):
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
