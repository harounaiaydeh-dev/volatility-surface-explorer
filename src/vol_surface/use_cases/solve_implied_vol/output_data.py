"""What the solve implied volatility use case produces."""

from dataclasses import dataclass

from vol_surface.domain.option import OptionQuote


@dataclass(frozen=True, slots=True)
class SolvedQuote:
    quote: OptionQuote
    volatility: float


@dataclass(frozen=True, slots=True)
class SolveImpliedVolOutputData:
    """Every quote is counted exactly once."""

    solved: tuple[SolvedQuote, ...]
    without_solution: int
    not_converged: int
