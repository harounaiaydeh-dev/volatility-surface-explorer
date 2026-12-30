"""What the screens that load a ticker say above their results, and while they load."""

from collections.abc import Sequence
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.view.loading_bar import LoadingBar
from vol_surface.view.style import ERROR_STYLE, MUTED, MUTED_STYLE, show_text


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
        self._line = QLabel()
        self._line.setTextFormat(Qt.TextFormat.RichText)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.loading)
        labels = (self.progress, self.hint, self.error, self.notice, self._line, self.detail)
        for label in labels:
            label.setWordWrap(True)
            layout.addWidget(label)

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
        self.facts = {fact.name: fact.value for fact in facts}
        texts = (
            f'<span style="color: {MUTED}">{escape(fact.name)}</span> <b>{escape(fact.value)}</b>'
            for fact in facts
        )
        gap = "&nbsp;" * 6 + " "
        show_text(self._line, gap.join(texts))
