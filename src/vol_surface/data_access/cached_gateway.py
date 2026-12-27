"""Adds caching to any options chain gateway."""

from collections.abc import Callable
from datetime import datetime, timedelta
from threading import Lock

from vol_surface.use_cases.gateways import (
    ChainCache,
    LoadedChain,
    MarketDataUnavailableError,
    OptionsChainGateway,
)


class CachedGateway(OptionsChainGateway):
    """Reuses recent chains, and falls back to older ones when the source is unavailable.

    Loads one chain at a time. If two screens want the same one, the second waits
    for the first download and then finds it in the cache.
    """

    def __init__(
        self,
        gateway: OptionsChainGateway,
        cache: ChainCache,
        max_age: timedelta,
        clock: Callable[[], datetime],
    ) -> None:
        self._gateway = gateway
        self._cache = cache
        self._max_age = max_age
        self._clock = clock
        self._lock = Lock()

    def load(self, ticker: str) -> LoadedChain:
        with self._lock:
            return self._load(ticker)

    def _load(self, ticker: str) -> LoadedChain:
        saved = self._cache.get(ticker)
        if saved is not None and self._clock() - saved.fetched_at <= self._max_age:
            return LoadedChain(saved)
        try:
            loaded = self._gateway.load(ticker)
        except MarketDataUnavailableError:
            if saved is None:
                raise
            return LoadedChain(saved, is_offline_copy=True)
        self._cache.put(loaded.chain)
        return loaded
