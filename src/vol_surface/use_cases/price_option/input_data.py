"""What the price option use case needs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PriceOptionInputData:
    """Rates and volatility are decimals and `time_to_expiry` is in years.

    A number is None when the user left it out or typed something that is not a
    number, so that every bad field can be reported together.
    """

    spot: float | None
    strike: float | None
    time_to_expiry: float | None
    rate: float | None
    dividend_yield: float | None
    volatility: float | None
    option_type: str  # "call" or "put"
    model: str  # one of the names the interactor was given
