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
        self._facts: Sequence[Fact] = ()
        self.line = QLabel()
        self.line.setTextFormat(Qt.TextFormat.RichText)
        self.line.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByKeyboard
        )
        self.line.linkActivated.connect(lambda _: self._show_detail(not self.detail.isVisible()))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.loading)
        labels = (self.progress, self.hint, self.error, self.notice, self.line, self.detail)
        for label in labels:
            label.setWordWrap(True)
            layout.addWidget(label)

    def show_result(self, error: str, notice: str, facts: Sequence[Fact], detail: str) -> None:
        show_text(self.error, error)
        show_text(self.notice, notice)
        self.detail.setText(detail)
        self._facts = facts
        self._show_detail(bool(error))  # it can be the reason for the error
        self.hint.setVisible(not (error or facts))

    @property
    def facts(self) -> dict[str, str]:
        return {fact.name: fact.value for fact in self._facts}

    def start_loading(self) -> None:
        self.hint.hide()
        self.progress.show()
        self.loading.start()

    def stop_loading(self) -> None:
        self.progress.hide()
        self.loading.stop()

    def _show_detail(self, shown: bool) -> None:
        """Show or hide what was left out, which the end of the line has a link for."""
        self.detail.setVisible(shown and bool(self.detail.text()))
        texts = [
            f'<span style="color: {MUTED}">{escape(fact.name)}</span> <b>{escape(fact.value)}</b>'
            for fact in self._facts
        ]
        if texts and self.detail.text():
            action = "Hide" if shown else "Show"
            texts.append(f'<a href="#" style="color: {MUTED}">{action} what was left out</a>')
        gap = "&nbsp;" * 6 + " "
        show_text(self.line, gap.join(texts))
