"""Converts expiry dates to the year fractions the pricing models use."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

_NEW_YORK = ZoneInfo("America/New_York")
_CLOSE = time(16)
_SECONDS_PER_YEAR = 365 * 24 * 60 * 60


def years_to_expiry(expiry: date, now: datetime) -> float:
    """Years from `now` to the 4 pm New York close on `expiry`. Not positive once expired."""
    close = datetime.combine(expiry, _CLOSE, _NEW_YORK)
    # Compared as timestamps because subtracting datetimes ignores daylight saving changes.
    return (close.timestamp() - now.timestamp()) / _SECONDS_PER_YEAR
