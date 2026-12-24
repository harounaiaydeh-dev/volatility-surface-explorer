"""Observable state shared by presenters, which set it, and views, which show it."""

from collections.abc import Callable
from typing import Generic, TypeVar

State = TypeVar("State")


class ViewModel(Generic[State]):
    """Knows nothing about Qt, so presenters can be tested without a UI."""

    def __init__(self, state: State) -> None:
        self._state = state
        self._observers: list[Callable[[State], None]] = []

    @property
    def state(self) -> State:
        return self._state

    def subscribe(self, observer: Callable[[State], None]) -> None:
        self._observers.append(observer)

    def update(self, state: State) -> None:
        self._state = state
        for observer in self._observers:
            observer(state)
