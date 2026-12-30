from collections.abc import Callable, Generator, Sequence

import pytest

from vol_surface.use_cases.explain_screen.input_data import Exchange, ExplainScreenInputData
from vol_surface.use_cases.explain_screen.interactor import MAX_EARLIER, ExplainScreenInteractor
from vol_surface.use_cases.explain_screen.output_boundary import (
    AnswerProblem,
    ExplainScreenOutputBoundary,
)
from vol_surface.use_cases.gateways import (
    LanguageModel,
    LanguageModelError,
    Message,
    ModelNotInstalledError,
    ModelNotRunningError,
    Role,
)

Calls = list[tuple[object, ...]]

QUESTION = ExplainScreenInputData(
    "Pricing", "What is this?", "An option.", ("Price: 10.45", "Strike: 100")
)


class FakeModel(LanguageModel):
    def __init__(self, *parts: str, error: LanguageModelError | None = None) -> None:
        self.parts = parts
        self.error = error
        self.messages: Sequence[Message] = ()
        self.closed = False

    @property
    def name(self) -> str:
        return "tiny"

    def reply(self, messages: Sequence[Message]) -> Generator[str]:
        self.messages = messages
        try:
            yield from self.parts
            if self.error:
                raise self.error
        finally:
            self.closed = True


class FakePresenter(ExplainScreenOutputBoundary):
    def __init__(self) -> None:
        self.calls: Calls = []
        self.on_answer: Callable[[], None] = lambda: None

    def present_question(self, screen: str, question: str) -> None:
        self.calls.append(("question", screen, question))

    def present_answer(self, text: str) -> None:
        self.calls.append(("answer", text))
        self.on_answer()

    def present_end(self, unknown_figures: tuple[str, ...]) -> None:
        self.calls.append(("end", unknown_figures))

    def present_failure(self, problem: AnswerProblem, model: str) -> None:
        self.calls.append(("failure", problem, model))


def run(model: FakeModel, input_data: ExplainScreenInputData = QUESTION) -> Calls:
    presenter = FakePresenter()
    ExplainScreenInteractor(presenter, model).execute(input_data)
    return presenter.calls


def test_reports_the_answer_as_it_grows() -> None:
    assert run(FakeModel(" It costs", " 10.45.")) == [
        ("question", "Pricing", "What is this?"),
        ("answer", "It costs"),
        ("answer", "It costs 10.45."),
        ("end", ()),
    ]


def test_warns_about_figures_the_screen_does_not_show() -> None:
    assert run(FakeModel("It will be", " worth 25.50."))[-1] == ("end", ("25.50",))


def test_a_figure_from_the_question_is_not_a_surprise() -> None:
    question = ExplainScreenInputData("Pricing", "What about 25.50?", "An option.", ())
    assert run(FakeModel("The screen does not show 25.50."), question)[-1] == ("end", ())


def test_the_model_gets_the_screen_and_the_latest_exchanges() -> None:
    model = FakeModel("Yes.")
    earlier = tuple(Exchange(f"q{i}", f"a{i}") for i in range(MAX_EARLIER + 2))
    run(
        model, ExplainScreenInputData("Pricing", " Why? ", "An option.", ("Price: 10.45",), earlier)
    )
    first, *others = model.messages
    assert first.role is Role.SYSTEM
    assert "An option." in first.text
    assert "- Price: 10.45" in first.text
    assert others[0] == Message(Role.USER, "q2")
    assert others[1] == Message(Role.ASSISTANT, "a2")
    assert others[-1] == Message(Role.USER, "Why?")
    assert len(others) == 2 * MAX_EARLIER + 1


def test_stopping_keeps_what_was_answered_and_stops_the_model() -> None:
    model, presenter = FakeModel("One.", " Two.", " Three."), FakePresenter()
    interactor = ExplainScreenInteractor(presenter, model)
    presenter.on_answer = interactor.stop
    interactor.execute(QUESTION)
    assert presenter.calls[1:] == [("answer", "One."), ("end", ())]
    assert model.closed

    model.parts = ("It costs 77",)  # the start of 77.50, say
    interactor.execute(QUESTION)
    assert presenter.calls[-1] == ("end", ())

    presenter.on_answer = lambda: None
    model.parts = ("One.", " Two.", " Three.")
    interactor.execute(QUESTION)  # the next question is answered in full
    assert presenter.calls[-2] == ("answer", "One. Two. Three.")


@pytest.mark.parametrize(
    ("error", "problem"),
    [
        (ModelNotRunningError(), AnswerProblem.NOT_RUNNING),
        (ModelNotInstalledError(), AnswerProblem.NO_MODEL),
        (LanguageModelError(), AnswerProblem.FAILED),
    ],
)
def test_reports_what_went_wrong(error: LanguageModelError, problem: AnswerProblem) -> None:
    calls = run(FakeModel("It", error=error))
    assert calls[-1] == ("failure", problem, "tiny")


def test_ignores_an_empty_question() -> None:
    assert run(FakeModel("Hello."), ExplainScreenInputData("Pricing", "  ", "An option.", ())) == []
