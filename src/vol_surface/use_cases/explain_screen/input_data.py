"""What the explain screen use case needs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Exchange:
    question: str
    answer: str


@dataclass(frozen=True, slots=True)
class ExplainScreenInputData:
    screen: str  # its name, which keeps the conversations about each screen apart
    question: str
    about: str  # what the screen shows, in a few sentences
    facts: tuple[str, ...]  # the figures on it, each with its name
    earlier: tuple[Exchange, ...] = ()  # oldest first
