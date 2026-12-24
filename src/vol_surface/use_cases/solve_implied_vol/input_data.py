"""What the solve implied volatility use case needs."""

from collections.abc import Sequence
from dataclasses import dataclass

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionQuote


@dataclass(frozen=True, slots=True)
class SolveImpliedVolInputData:
    market: MarketInputs
    quotes: Sequence[OptionQuote]
