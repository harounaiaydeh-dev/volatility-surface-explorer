"""What the screens that load a ticker say above their results, and while they load."""

from collections.abc import Sequence

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.view.loading_bar import LoadingBar
from vol_surface.view.style import ERROR_STYLE, MUTED_STYLE, show_text


class ResultHeader(QWidget):
    """Hides whatever it has no text for. Shows `hint` until there is a first result."""

    def __init__(self, hint: str) -> None:
        super().__init__()
        self.hint = QLabel(hint)
        self.hint.setStyleSheet(MUTED_STYLE)
        self.loading = LoadingBar()
        self.progress = QLabel("Loading. Tickers with many expiries can take a while.")
        self.progress.setStyleSheet(MUTED_STYLE)
        self.progress.hide()
        self.error = QLabel()
        self.error.setStyleSheet(ERROR_STYLE)
        self.notice = QLabel()
        self.notice.setStyleSheet("font-weight: 600;")
        self.detail = QLabel()
        self.detail.setStyleSheet(MUTED_STYLE)
        self.facts: dict[str, str] = {}
        self._strip = QFrame()
        self._strip.setObjectName("card")
        self._strip_layout = QHBoxLayout(self._strip)
        self._strip_layout.setContentsMargins(20, 12, 20, 12)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self.loading)
        for label in (self.progress, self.hint, self.error, self.notice):
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addWidget(self._strip)
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)

    def show_result(self, error: str, notice: str, facts: Sequence[Fact], detail: str) -> None:
        show_text(self.error, error)
        show_text(self.notice, notice)
        show_text(self.detail, detail)
        self._show_facts(facts)
        self.hint.setVisible(not (error or facts))

    def start_loading(self) -> None:
        self.hint.hide()
        self.progress.show()
        self.loading.start()

    def stop_loading(self) -> None:
        self.progress.hide()
        self.loading.stop()

    def _show_facts(self, facts: Sequence[Fact]) -> None:
        while item := self._strip_layout.takeAt(0):
            if widget := item.widget():
                widget.hide()
                widget.deleteLater()
        for fact in facts:
            self._strip_layout.addWidget(_fact_widget(fact), 1)
        self._strip.setVisible(bool(facts))
        self.facts = {fact.name: fact.value for fact in facts}


def _fact_widget(fact: Fact) -> QWidget:
    name = QLabel(fact.name)
    name.setStyleSheet(f"{MUTED_STYLE} font-size: 14px;")
    value = QLabel(fact.value)
    value.setStyleSheet("font-size: 18px; font-weight: 600;")
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(2)
    layout.addWidget(name)
    layout.addWidget(value)
    return widget
