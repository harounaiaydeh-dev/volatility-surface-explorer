"""What the load chain use case produces."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum


@dataclass(frozen=True, slots=True)
class QuoteOutputData:
    expiry: date
    strike: float
    option_type: str  # "call" or "put"
    bid: float
    ask: float
    volume: int
    open_interest: int


@dataclass(frozen=True, slots=True)
class LoadChainOutputData:
    ticker: str
    spot: float
    rate: float
    dividend_yield: float
    age: timedelta
    is_offline_copy: bool
    quotes: tuple[QuoteOutputData, ...]  # those that passed every filter
    removed: Mapping[str, int]  # reason -> number of quotes, only for reasons that applied


class LoadChainProblem(Enum):
    NO_TICKER = "no ticker given"
    UNKNOWN_TICKER = "unknown ticker"
    NO_OPTIONS = "no listed options"
    UNAVAILABLE = "data source unavailable"
