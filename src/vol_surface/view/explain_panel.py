"""The panel beside a screen that explains what is on it and answers questions."""

from collections.abc import Container
from dataclasses import replace
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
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


class ExplainPanel(QWidget):
    # Moves state from the worker's thread to the UI thread, as in ChainView.
    _state_changed = Signal(object)

    def __init__(
        self, controller: ExplainScreenController, view_model: ViewModel[ExplainScreenState]
    ) -> None:
        super().__init__()
        self.setFixedWidth(WIDTH)
        self._controller = controller
        self._state = view_model.state
        self._context: ScreenContext | None = None
        self._worker = Worker(self)
        self._worker.failed.connect(self._fail)

        heading = QLabel("What this shows")
        heading.setObjectName("sectionTitle")
        self.about = Prose()
        self.suggestions = QWidget()
        self._links = QVBoxLayout(self.suggestions)
        self._links.setContentsMargins(0, 0, 0, 0)
        self._links.setSpacing(4)
        self.questions: list[QPushButton] = []  # that a click asks

        self._answers = QWidget()
        self.exchanges: list[ExchangeWidget] = []
        self._list = QVBoxLayout(self._answers)
        self._list.setContentsMargins(0, 0, 8, 0)
        self._list.setSpacing(12)
        self._list.addWidget(heading)
        self._list.addWidget(self.about)
        self._list.addSpacing(12)
        self._list.addWidget(self.suggestions)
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
        self.question.setObjectName("sentence")
        self.question.setPlaceholderText("Ask about this screen")
        self.question.returnPressed.connect(self._ask_typed)
        self.send = QPushButton("Ask")
        self.send.clicked.connect(self._ask_or_stop)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.question, 1)
        row.addWidget(self.send)
        note = Prose(
            "Answers come from an AI model on this computer, and nothing is sent anywhere. "
            "It can be wrong."
        )
        note.setStyleSheet(MUTED_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 32, 0)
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

        screen = self._context.screen if self._context else ""
        exchanges = [exchange for exchange in state.exchanges if exchange.screen == screen]
        while len(self.exchanges) < len(exchanges):
            self.exchanges.append(ExchangeWidget())
            self._list.insertWidget(self._list.indexOf(self.suggestions), self.exchanges[-1])
        while len(self.exchanges) > len(exchanges):
            self.exchanges.pop().deleteLater()
        for widget, exchange in zip(self.exchanges, exchanges, strict=True):
            widget.show_exchange(exchange)
        self._suggest({exchange.question for exchange in exchanges})

    def _suggest(self, asked: Container[str]) -> None:
        """Offer the questions that have not been asked, once there is time for another."""
        questions = self._context.questions if self._context else ()
        questions = tuple(question for question in questions if question not in asked)
        if questions != tuple(link.text() for link in self.questions):
            for link in self.questions:
                self._links.removeWidget(link)
                link.hide()
                link.deleteLater()
            self.questions = [self._link(question) for question in questions]
        self.suggestions.setVisible(bool(questions) and not self._state.is_answering)

    def _link(self, question: str) -> QPushButton:
        link = QPushButton(question)
        link.setObjectName("link")
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.clicked.connect(lambda: self._ask(question))
        self._links.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)
        return link

    def _follow(self, _: int, bottom: int) -> None:
        if self._following:
            self.area.verticalScrollBar().setValue(bottom)

    def _scrolled(self, position: int) -> None:
        if position < self.area.verticalScrollBar().maximum():
            self._following = False


class Prose(QLabel):
    """Text in paragraphs, with enough room between the lines to read a lot of it."""

    def __init__(self, text: str = "") -> None:
        super().__init__()
        self._text = ""
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setText(text)

    def text(self) -> str:
        return self._text

    def setText(self, text: str) -> None:
        self._text = text
        paragraphs = [part for part in text.split("\n") if part.strip()]
        super().setText(
            "".join(
                f'<p style="line-height: 118%; margin: {10 if position else 0}px 0 0 0">'
                f"{escape(part)}</p>"  # an answer could contain anything
                for position, part in enumerate(paragraphs)
            )
        )


class ExchangeWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.question, self.answer, self.note = Prose(), Prose(), Prose()
        self.question.setObjectName("question")
        self.question.setContentsMargins(0, 12, 0, 0)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        for label in (self.question, self.answer, self.note):
            layout.addWidget(label)

    def show_exchange(self, exchange: ExchangeState) -> None:
        self.question.setText(exchange.question)
        waiting = not (exchange.answer or exchange.error)
        self.answer.setText("Thinking\N{HORIZONTAL ELLIPSIS}" if waiting else exchange.answer)
        self.answer.setStyleSheet(MUTED_STYLE if waiting else "")
        self.answer.setVisible(waiting or bool(exchange.answer))
        self.note.setStyleSheet(ERROR_STYLE if exchange.error else WARNING_STYLE)
        show_text(self.note, exchange.error or exchange.warning)
