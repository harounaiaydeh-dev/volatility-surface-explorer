"""What the options chain screen shows."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LoadChainState:
    """Text ready for display. Empty values mean there is nothing to show."""

    summary: str = ""
    notice: str = ""  # something the user should know about the data's age
    removed: str = ""
    rows: tuple[tuple[str, ...], ...] = ()  # one text per entry in COLUMNS
    error: str = ""


COLUMNS = ("Expiry", "Strike", "Type", "Bid", "Ask", "Volume", "Open interest")
