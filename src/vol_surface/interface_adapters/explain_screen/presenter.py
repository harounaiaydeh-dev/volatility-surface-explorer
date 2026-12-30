"""Formats answers about a screen for the explain panel."""

from dataclasses import replace

from vol_surface.interface_adapters.explain_screen.state import ExchangeState, ExplainScreenState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.explain_screen.output_boundary import (
    AnswerProblem,
    ExplainScreenOutputBoundary,
)

MESSAGES = {
    AnswerProblem.NOT_RUNNING: (
        "Answers need Ollama, a free app that runs AI models on your own computer. "
        "Install it from ollama.com, open it, then ask again."
    ),
    AnswerProblem.NO_MODEL: (
        "Ollama is running, but it does not have the model yet. Open a terminal and run "
        "this once, then ask again:\n\nollama pull {model}"
    ),
    AnswerProblem.FAILED: (
        "The AI model stopped before it was done. It may be short of memory, "
        "so close a few other apps and ask again."
    ),
}


class ExplainScreenPresenter(ExplainScreenOutputBoundary):
    def __init__(self, view_model: ViewModel[ExplainScreenState]) -> None:
        self._view_model = view_model

    def present_question(self, screen: str, question: str) -> None:
        exchanges = (*self._view_model.state.exchanges, ExchangeState(screen, question))
        self._view_model.update(ExplainScreenState(exchanges, is_answering=True))

    def present_answer(self, text: str) -> None:
        self._update_last(is_answering=True, answer=text)

    def present_end(self, unknown_figures: tuple[str, ...]) -> None:
        warning = ""
        if unknown_figures:
            warning = (
                f"Not on this screen: {', '.join(unknown_figures)}. "
                "The AI worked it out or made it up, so do not rely on it."
            )
        if self._view_model.state.exchanges[-1].answer:
            self._update_last(is_answering=False, warning=warning)
        else:
            self._update_last(is_answering=False, error="There was no answer.")

    def present_failure(self, problem: AnswerProblem, model: str) -> None:
        self._update_last(is_answering=False, error=MESSAGES[problem].format(model=model))

    def _update_last(self, is_answering: bool, **changes: str) -> None:
        *others, last = self._view_model.state.exchanges
        self._view_model.update(
            ExplainScreenState((*others, replace(last, **changes)), is_answering)
        )
