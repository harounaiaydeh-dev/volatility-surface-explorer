"""Asks a language model to explain the figures on a screen."""

from collections.abc import Sequence
from contextlib import closing
from threading import Event

from vol_surface.use_cases.explain_screen.figures import unknown_figures
from vol_surface.use_cases.explain_screen.input_boundary import ExplainScreenInputBoundary
from vol_surface.use_cases.explain_screen.input_data import Exchange, ExplainScreenInputData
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

MAX_EARLIER = 3  # exchanges to repeat to the model, which slows down as they add up

_INSTRUCTIONS = """\
You explain one screen of an app that analyses options, to someone who is learning about them.

What the screen shows:
{about}

Figures on the screen:
{facts}

Rules:
- Use only the figures above. Never work out, estimate or invent another number.
- If they do not answer the question, say that the screen does not show it.
- Never say what to buy or sell, or where the price will go.
- Use plain English and explain any technical word. Write at most 120 words, in short \
paragraphs, without headings, lists or formulas."""


class ExplainScreenInteractor(ExplainScreenInputBoundary):
    """The model only puts into words what the app has worked out already."""

    def __init__(self, presenter: ExplainScreenOutputBoundary, model: LanguageModel) -> None:
        self._presenter = presenter
        self._model = model
        self._stopped = Event()

    def stop(self) -> None:
        self._stopped.set()

    def execute(self, input_data: ExplainScreenInputData) -> None:
        question = input_data.question.strip()
        if not question:
            return
        self._stopped.clear()
        self._presenter.present_question(input_data.screen, question)
        instructions = _INSTRUCTIONS.format(
            about=input_data.about, facts="\n".join(f"- {fact}" for fact in input_data.facts)
        )
        answer = ""
        try:
            with closing(
                self._model.reply(_messages(instructions, input_data.earlier, question))
            ) as parts:
                for part in parts:
                    if self._stopped.is_set():
                        break
                    answer += part
                    self._presenter.present_answer(answer.strip())
        except LanguageModelError as error:
            self._presenter.present_failure(_problem(error), self._model.name)
            return
        if self._stopped.is_set():
            answer = answer.rpartition(" ")[0]  # the last figure may be incomplete
        sources = "\n".join((input_data.about, *input_data.facts, question))
        self._presenter.present_end(unknown_figures(answer, sources))


def _messages(instructions: str, earlier: Sequence[Exchange], question: str) -> list[Message]:
    messages = [Message(Role.SYSTEM, instructions)]
    for exchange in earlier[-MAX_EARLIER:]:
        messages.append(Message(Role.USER, exchange.question))
        messages.append(Message(Role.ASSISTANT, exchange.answer))
    return [*messages, Message(Role.USER, question)]


def _problem(error: LanguageModelError) -> AnswerProblem:
    if isinstance(error, ModelNotRunningError):
        return AnswerProblem.NOT_RUNNING
    if isinstance(error, ModelNotInstalledError):
        return AnswerProblem.NO_MODEL
    return AnswerProblem.FAILED
