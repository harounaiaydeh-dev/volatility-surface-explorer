"""What the arbitrage screen shows."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CheckArbitrageState:
    """Text ready for display. Empty values mean there is nothing to show."""

    summary: str = ""
    notice: str = ""  # something the user should know about the data's age
    result: str = ""
    rows: tuple[tuple[str, ...], ...] = ()  # one text per entry in COLUMNS
    error: str = ""


COLUMNS = ("Expiry", "Problem", "Details", "Profit per share")
