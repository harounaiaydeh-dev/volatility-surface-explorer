"""What the explain panel shows."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ScreenContext:
    """What there is to say about a screen as it is now."""

    screen: str
    about: str  # shown to the user in paragraphs, with or without a language model
    facts: tuple[str, ...]
    background: str = ""  # what a small language model may not know, or get wrong
    questions: tuple[str, ...] = ()  # to ask with one click


@dataclass(frozen=True, slots=True)
class ExchangeState:
    """Empty values mean there is nothing to show."""

    screen: str
    question: str
    answer: str = ""
    warning: str = ""  # why the answer should be checked
    error: str = ""


@dataclass(frozen=True, slots=True)
class ExplainScreenState:
    exchanges: tuple[ExchangeState, ...] = ()  # about every screen, oldest first
    is_answering: bool = False  # the last of them
