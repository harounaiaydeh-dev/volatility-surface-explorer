"""The panel beside a screen that explains what is on it and answers questions."""

from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from vol_surface.interface_adapters.explain_screen.controller import ExplainScreenController
from vol_surface.interface_adapters.explain_screen.state import (
    ExchangeState,
    ExplainScreenState,
    ScreenContext,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.view.style import ERROR_STYLE, MUTED_STYLE, WARNING_STYLE, show_text
from vol_surface.view.worker import Worker

WIDTH = 340

_FIRST_QUESTION = "Explain what I am looking at."


class ExplainPanel(QFrame):
    # Moves state from the worker's thread to the UI thread, as in ChainView.
    _state_changed = Signal(object)

    def __init__(
        self, controller: ExplainScreenController, view_model: ViewModel[ExplainScreenState]
    ) -> None:
        super().__init__()
        self.setObjectName("explainPanel")
        self.setFixedWidth(WIDTH)
        self._controller = controller
        self._state = view_model.state
        self._context: ScreenContext | None = None
        self._worker = Worker(self)
        self._worker.failed.connect(self._fail)

        heading = QLabel("What this shows")
        heading.setObjectName("sectionTitle")
        self.about = _text()
        self.explain = QPushButton("Explain more")
        self.explain.clicked.connect(lambda: self._ask(_FIRST_QUESTION))

        self._answers = QWidget()
        self.exchanges: list[ExchangeWidget] = []
        self._list = QVBoxLayout(self._answers)
        self._list.setContentsMargins(0, 0, 8, 0)
        self._list.setSpacing(16)
        self._list.addWidget(heading)
        self._list.addWidget(self.about)
        self._list.addWidget(self.explain)
        self._list.addStretch(1)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setWidget(self._answers)
        self._following = False  # the newest words, until the user scrolls up
        bar = self.area.verticalScrollBar()
        bar.rangeChanged.connect(self._follow)
        bar.valueChanged.connect(self._scrolled)

        self.question = QLineEdit()
        self.question.setPlaceholderText("Ask about this screen")
        self.question.returnPressed.connect(self._ask_typed)
        self.send = QPushButton("Ask")
        self.send.clicked.connect(self._ask_or_stop)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.question, 1)
        row.addWidget(self.send)
        note = _text(
            "Answers come from an AI model on this computer, and nothing is sent anywhere. "
            "It can be wrong."
        )
        note.setStyleSheet(MUTED_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 12, 20)
        layout.setSpacing(12)
        layout.addWidget(self.area, 1)
        layout.addLayout(row)
        layout.addWidget(note)

        self._state_changed.connect(self._show)
        view_model.subscribe(self._state_changed.emit)
        self._show(view_model.state)

    def show_context(self, context: ScreenContext) -> None:
        """Explain this screen from now on, with the conversation there was about it."""
        if self._context is None or context.screen != self._context.screen:
            self._following = False
        self._context = context
        self.about.setText(context.about)
        self._show(self._state)

    def _ask_typed(self) -> None:
        if self.question.text().strip() and self._ask(self.question.text()):
            self.question.clear()

    def _ask_or_stop(self) -> None:
        if self._state.is_answering:
            self.send.setEnabled(False)  # until it has, which takes until the next word
            self._controller.stop()
        else:
            self._ask_typed()

    def _ask(self, question: str) -> bool:
        context, earlier = self._context, self._state.exchanges
        if context is None or self._state.is_answering:
            return False
        self._following = True
        # Takes effect at once, so that a second click cannot ask again.
        self._show(ExplainScreenState(earlier, is_answering=True))
        self._worker.start(lambda: self._controller.ask(question, context, earlier))
        return True

    def _fail(self) -> None:
        """Something unexpected went wrong, which the worker has logged."""
        exchanges = self._state.exchanges
        if exchanges:
            exchanges = (*exchanges[:-1], replace(exchanges[-1], error="Something went wrong."))
        self._show(ExplainScreenState(exchanges))

    def _show(self, state: ExplainScreenState) -> None:
        stopping = state.is_answering and self._state.is_answering and not self.send.isEnabled()
        self._state = state
        self.send.setText("Stop" if state.is_answering else "Ask")
        self.send.setEnabled(not stopping)
        self.explain.setEnabled(not state.is_answering)

        screen = self._context.screen if self._context else ""
        exchanges = [exchange for exchange in state.exchanges if exchange.screen == screen]
        while len(self.exchanges) < len(exchanges):
            self.exchanges.append(ExchangeWidget())
            self._list.insertWidget(self._list.count() - 1, self.exchanges[-1])
        while len(self.exchanges) > len(exchanges):
            self.exchanges.pop().deleteLater()
        for widget, exchange in zip(self.exchanges, exchanges, strict=True):
            widget.show_exchange(exchange)
        self.explain.setVisible(not exchanges)

    def _follow(self, _: int, bottom: int) -> None:
        if self._following:
            self.area.verticalScrollBar().setValue(bottom)

    def _scrolled(self, position: int) -> None:
        if position < self.area.verticalScrollBar().maximum():
            self._following = False


class ExchangeWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.question, self.answer, self.note = _text(), _text(), _text()
        self.question.setObjectName("question")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        for label in (self.question, self.answer, self.note):
            layout.addWidget(label)

    def show_exchange(self, exchange: ExchangeState) -> None:
        self.question.setText(exchange.question)
        waiting = not (exchange.answer or exchange.error)
        self.answer.setText("Thinking\N{HORIZONTAL ELLIPSIS}" if waiting else exchange.answer)
        self.answer.setVisible(waiting or bool(exchange.answer))
        self.note.setStyleSheet(ERROR_STYLE if exchange.error else WARNING_STYLE)
        show_text(self.note, exchange.error or exchange.warning)


def _text(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText)  # an answer could contain anything
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label
