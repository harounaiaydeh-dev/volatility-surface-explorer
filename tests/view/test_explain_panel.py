"""Drives the real panel in the real window, with a model that answers what it is told to."""

import threading
from collections.abc import Callable, Generator, Iterator, Sequence

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from vol_surface.app.main import (
    build_arbitrage_view,
    build_chain_view,
    build_explain_panel,
    build_pricing_view,
    build_surface_view,
    now,
)
from vol_surface.data_access.demo_gateway import DemoGateway
from vol_surface.use_cases.gateways import LanguageModel, Message, ModelNotRunningError
from vol_surface.view.explain_panel import ExplainPanel, Prose
from vol_surface.view.main_window import MainWindow
from vol_surface.view.pricing_view import PricingView
from vol_surface.view.shared_ticker import SharedTicker


class FakeModel(LanguageModel):
    def __init__(self) -> None:
        self.parts: tuple[str, ...] = ("An ", "option.")
        self.error: Exception | None = None
        self.messages: Sequence[Message] = ()
        self.go_on = threading.Event()  # it waits for this after the first part
        self.go_on.set()

    @property
    def name(self) -> str:
        return "tiny"

    def reply(self, messages: Sequence[Message]) -> Generator[str]:
        self.messages = messages
        if self.error:
            raise self.error
        for part in self.parts:
            yield part
            self.go_on.wait(5)


@pytest.fixture
def model() -> FakeModel:
    return FakeModel()


@pytest.fixture
def window(model: FakeModel) -> Iterator[MainWindow]:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(build_explain_panel(model))
    gateway, ticker = DemoGateway(now), SharedTicker("DEMO")
    window.add_screen(build_pricing_view(), "Pricing")
    for build in (build_chain_view, build_surface_view, build_arbitrage_view):
        screen = build(gateway, ticker)
        window.add_screen(screen, "Screen", screen.bar)
    window.resize(1000, 700)
    window.show()
    app.processEvents()
    yield window
    model.go_on.set()
    window.close()


@pytest.fixture
def panel(window: MainWindow) -> ExplainPanel:
    """Opened beside the pricing screen."""
    QTest.mouseClick(window.explain, Qt.MouseButton.LeftButton)
    assert window.panel is not None
    return window.panel


def until(condition: Callable[[], bool]) -> None:
    for _ in range(1000):  # up to 10 seconds, handling Qt events meanwhile
        if condition():
            return
        QTest.qWait(10)
    pytest.fail("it did not happen")


def ask(panel: ExplainPanel, question: str) -> None:
    panel.question.setText(question)
    QTest.keyClick(panel.question, Qt.Key.Key_Return)


def ask_and_wait(panel: ExplainPanel, question: str) -> None:
    ask(panel, question)
    until(lambda: panel.send.text() == "Ask")
    QTest.qWait(10)  # Qt shows a new widget only after the events that added it


def test_opens_and_closes(window: MainWindow) -> None:
    assert window.panel is not None
    assert not window.panel.isVisible()
    window.explain.click()
    assert window.panel.isVisible()
    window.explain.click()
    assert not window.panel.isVisible()


def test_window_gets_its_size_back(window: MainWindow) -> None:
    before = window.width()
    window.explain.click()
    window.explain.click()
    assert window.width() == before


def test_window_stays_on_the_display(window: MainWindow) -> None:
    display = window.screen().availableGeometry()
    window.move(display.right() - window.width() - 10, window.y())
    window.explain.click()
    if window.width() <= display.width():  # the test display can be a small one
        assert display.contains(window.geometry())


def test_explains_without_a_model(window: MainWindow, panel: ExplainPanel) -> None:
    assert "the call is worth 10.4506" in panel.about.text()
    screen = window.screens.currentWidget()
    assert isinstance(screen, PricingView)
    volatility = screen.fields["volatility"].input
    volatility.selectAll()
    QTest.keyClicks(volatility, "30")
    until(lambda: "14.2313" in panel.about.text())


def test_follows_the_screens(window: MainWindow, panel: ExplainPanel) -> None:
    expected = ("busiest call", "Protection against a fall", "The chosen problem")
    for position, text in enumerate(expected, start=1):
        window.navigation._group.button(position).click()
        until(lambda text=text: text in panel.about.text())  # type: ignore[misc]


def test_shows_the_answer(panel: ExplainPanel) -> None:
    panel.questions[0].click()
    assert not panel.suggestions.isVisible()  # one at a time
    until(lambda: panel.send.text() == "Ask")
    QTest.qWait(10)
    [exchange] = panel.exchanges
    assert exchange.answer.text() == "An option."
    assert not exchange.note.isVisible()
    assert "10.4506" in panel.about.text()


def test_suggests_questions_until_they_are_asked(
    window: MainWindow, panel: ExplainPanel, model: FakeModel
) -> None:
    first, second, third = [link.text() for link in panel.questions]
    panel.questions[1].click()
    until(lambda: panel.send.text() == "Ask")
    assert model.messages[-1].text == second
    assert [link.text() for link in panel.questions] == [first, third]
    assert panel.suggestions.isVisible()
    for question in (first, third):
        ask_and_wait(panel, question)  # typing it counts too
    assert not panel.suggestions.isVisible()
    window.navigation._group.button(1).click()
    assert len(panel.questions) == 3  # about another screen


def test_shows_an_answer_as_it_is_written() -> None:
    QApplication.instance() or QApplication([])
    prose = Prose("One <b>bold</b> & more\n\nTwo")
    assert prose.text() == "One <b>bold</b> & more\n\nTwo"
    document = QTextDocument()
    document.setHtml(QLabel.text(prose))
    assert document.toPlainText() == "One <b>bold</b> & more\nTwo"


def test_warns_about_a_made_up_figure(panel: ExplainPanel, model: FakeModel) -> None:
    model.parts = ("Worth 77.77 soon.",)
    ask_and_wait(panel, "What next?")
    assert "77.77" in panel.exchanges[0].note.text()
    assert panel.exchanges[0].note.isVisible()


def test_keeps_the_newest_words_in_sight(panel: ExplainPanel, model: FakeModel) -> None:
    bar = panel.area.verticalScrollBar()
    model.parts = ("word " * 400, "and 77.77.")
    ask_and_wait(panel, "Why?")
    QTest.qWait(50)
    assert bar.maximum() > 0
    assert bar.value() == bar.maximum()  # with the warning, which comes last

    model.go_on.clear()
    ask(panel, "Again?")
    until(lambda: len(panel.exchanges) == 2 and "word" in panel.exchanges[1].answer.text())
    bar.setValue(0)  # to read something above
    model.go_on.set()
    until(lambda: panel.send.text() == "Ask")
    QTest.qWait(50)
    assert bar.value() == 0


def test_says_how_to_get_a_model(panel: ExplainPanel, model: FakeModel) -> None:
    model.error = ModelNotRunningError()
    ask_and_wait(panel, "Why?")
    assert "ollama.com" in panel.exchanges[0].note.text()
    assert not panel.exchanges[0].answer.isVisible()


def test_survives_an_unexpected_failure(panel: ExplainPanel, model: FakeModel) -> None:
    model.error = RuntimeError("a bug")
    ask_and_wait(panel, "Why?")
    assert "went wrong" in panel.exchanges[0].note.text()
    model.error = None
    ask_and_wait(panel, "Again?")
    assert panel.exchanges[1].answer.text() == "An option."


def test_stops_when_asked_to(panel: ExplainPanel, model: FakeModel) -> None:
    model.go_on.clear()
    ask(panel, "Why?")
    until(lambda: bool(panel.exchanges) and panel.exchanges[0].answer.text() == "An")
    assert panel.send.text() == "Stop"
    ask(panel, "Another?")  # has to wait
    assert panel.question.text() == "Another?"
    panel.send.click()
    assert not panel.send.isEnabled()
    model.go_on.set()
    until(lambda: panel.send.text() == "Ask")
    assert panel.send.isEnabled()
    assert panel.exchanges[0].answer.text() == "An"


def test_every_screen_has_its_own_conversation(
    window: MainWindow, panel: ExplainPanel, model: FakeModel
) -> None:
    ask_and_wait(panel, "About pricing?")
    window.navigation._group.button(1).click()
    assert panel.exchanges == []
    until(lambda: "busiest" in panel.about.text())
    ask_and_wait(panel, "About the chain?")
    assert "About pricing?" not in [message.text for message in model.messages]
    window.navigation._group.button(0).click()
    assert [exchange.question.text() for exchange in panel.exchanges] == ["About pricing?"]


def test_ignores_an_empty_question(panel: ExplainPanel, model: FakeModel) -> None:
    ask(panel, "   ")
    assert panel.send.text() == "Ask"
    assert not model.messages
