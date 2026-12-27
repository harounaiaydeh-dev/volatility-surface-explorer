"""What the check arbitrage use case needs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CheckArbitrageInputData:
    ticker: str
