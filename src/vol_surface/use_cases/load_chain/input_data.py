"""What the load chain use case needs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LoadChainInputData:
    ticker: str
