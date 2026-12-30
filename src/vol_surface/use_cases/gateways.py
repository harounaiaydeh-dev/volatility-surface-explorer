"""Interfaces the use cases need from the outside world, and the errors they may raise."""

from abc import ABC, abstractmethod
from collections.abc import Generator, Sequence
from dataclasses import dataclass
from enum import Enum

from vol_surface.domain.chain import OptionsChain
from vol_surface.domain.surface import VolatilityPoint, VolatilitySurface


class MarketDataError(Exception):
    """An options chain could not be loaded."""


class UnknownTickerError(MarketDataError):
    """No such ticker."""


class NoOptionsError(MarketDataError):
    """The ticker exists but has no listed options."""


class MarketDataUnavailableError(MarketDataError):
    """The data source could not be reached or did not answer properly."""


@dataclass(frozen=True, slots=True)
class LoadedChain:
    chain: OptionsChain
    is_offline_copy: bool = False  # saved data, used because the source was unavailable


class OptionsChainGateway(ABC):
    @abstractmethod
    def load(self, ticker: str) -> LoadedChain:
        """Load every unexpired quote. `ticker` is upper case.

        Raises UnknownTickerError, NoOptionsError or MarketDataUnavailableError.
        """


class ChainCache(ABC):
    """Saving is best effort: a cache that fails behaves like an empty one."""

    @abstractmethod
    def get(self, ticker: str) -> OptionsChain | None: ...

    @abstractmethod
    def put(self, chain: OptionsChain) -> None:
        """Save the chain, replacing any earlier one for the same ticker."""


class SurfaceInterpolator(ABC):
    @abstractmethod
    def interpolate(self, points: Sequence[VolatilityPoint]) -> VolatilitySurface:
        """Fit a surface through the points, without extrapolating beyond them.

        Needs at least two expiries, each with at least two different strikes.
        """


class LanguageModelError(Exception):
    """The language model could not answer."""


class ModelNotRunningError(LanguageModelError):
    """The program that runs the model is not installed or not started."""


class ModelNotInstalledError(LanguageModelError):
    """That program is running, but does not have the model."""


class Role(Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    text: str


class LanguageModel(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """What the user would install it by."""

    @abstractmethod
    def reply(self, messages: Sequence[Message]) -> Generator[str]:
        """The next message, in parts as they are written. Closing it stops the model.

        Raises ModelNotRunningError, ModelNotInstalledError or LanguageModelError.
        """
