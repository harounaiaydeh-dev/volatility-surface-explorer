"""Interface the explain screen use case reports to, implemented by the presenter."""

from abc import ABC, abstractmethod
from enum import Enum, auto


class AnswerProblem(Enum):
    NOT_RUNNING = auto()
    NO_MODEL = auto()
    FAILED = auto()


class ExplainScreenOutputBoundary(ABC):
    @abstractmethod
    def present_question(self, screen: str, question: str) -> None: ...

    @abstractmethod
    def present_answer(self, text: str) -> None:
        """Everything answered so far. Called again each time there is more."""

    @abstractmethod
    def present_end(self, unknown_figures: tuple[str, ...]) -> None:
        """The answer is complete. The figures are those in it that the screen does not show."""

    @abstractmethod
    def present_failure(self, problem: AnswerProblem, model: str) -> None: ...
