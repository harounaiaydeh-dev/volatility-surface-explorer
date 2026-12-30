"""What the check arbitrage use case produces."""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True, slots=True)
class PriceOutputData:
    strike: float
    bid: float
    ask: float


@dataclass(frozen=True, slots=True)
class TradeOutputData:
    """Options on one expiry whose quotes would allow a certain profit."""

    problem: str
    expiry: date
    option_type: str  # "call" or "put"
    buy_strikes: tuple[float, ...]
    sell_strike: float
    profit: float  # per share sold
    prices: tuple[PriceOutputData, ...]  # every option it was compared with, by strike


@dataclass(frozen=True, slots=True)
class CalendarOutputData:
    """A place on the surface where total variance falls as expiry gets longer."""

    log_moneyness: float
    near_years: float
    far_years: float
    near_volatility: float
    far_volatility: float
    term: tuple[tuple[float, float], ...]  # years and volatility, at this place on the surface


@dataclass(frozen=True, slots=True)
class CheckArbitrageOutputData:
    ticker: str
    spot: float
    rate: float
    dividend_yield: float
    age: timedelta
    is_offline_copy: bool
    quotes_checked: int  # those that passed every filter
    trades: tuple[TradeOutputData, ...]  # in order of expiry
    calendar: tuple[CalendarOutputData, ...] | None  # None if no surface could be built
