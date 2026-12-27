"""What the options chain screen shows."""

from dataclasses import dataclass

from vol_surface.interface_adapters.chain_text import Fact


@dataclass(frozen=True, slots=True)
class LoadChainState:
    """Text ready for display. Empty values mean there is nothing to show."""

    facts: tuple[Fact, ...] = ()
    notice: str = ""  # something the user should know about the data's age
    detail: str = ""  # what was left out, and why
    rows: tuple[tuple[str, ...], ...] = ()  # one text per entry in COLUMNS
    error: str = ""


COLUMNS = ("Expiry", "Strike", "Type", "Bid", "Ask", "Volume", "Open interest")
