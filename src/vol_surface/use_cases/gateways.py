"""Interfaces the use cases need from the outside world, and the errors they may raise."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from vol_surface.domain.chain import OptionsChain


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
