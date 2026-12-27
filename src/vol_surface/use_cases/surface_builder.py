"""Turns a filtered chain into a volatility surface. Shared by the use cases that need one."""

import math
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.domain.surface import VolatilityPoint, VolatilitySurface
from vol_surface.use_cases.filtered_chain import FilteredChain
from vol_surface.use_cases.gateways import SurfaceInterpolator
from vol_surface.use_cases.solve_implied_vol.input_boundary import SolveImpliedVolInputBoundary
from vol_surface.use_cases.solve_implied_vol.input_data import SolveImpliedVolInputData
from vol_surface.use_cases.solve_implied_vol.output_data import SolvedQuote

MIN_EXPIRIES = 2
MIN_STRIKES_PER_EXPIRY = 3
# In the last few days a one cent error in the price moves the volatility a lot.
MIN_YEARS_TO_EXPIRY = 7 / 365

IN_THE_MONEY = "in the money"
EXPIRING = "expiring within a week"
DUPLICATE = "repeating another quote's strike and expiry"
NO_SOLUTION = "with no volatility that explains the price"
NOT_CONVERGED = "where the solver did not converge"
SPARSE_EXPIRY = f"on expiries with under {MIN_STRIKES_PER_EXPIRY} usable strikes"


@dataclass(frozen=True, slots=True)
class BuiltSurface:
    surface: VolatilitySurface | None  # None if too few quotes or expiries were usable
    smiles: Mapping[date, Sequence[SolvedQuote]]  # by expiry, each in order of strike
    left_out: Mapping[str, int]  # reason -> number of quotes, only for reasons that applied


class SurfaceBuilder:
    def __init__(
        self, solve_implied_vol: SolveImpliedVolInputBoundary, interpolator: SurfaceInterpolator
    ) -> None:
        self._solve_implied_vol = solve_implied_vol
        self._interpolator = interpolator

    def build(self, chain: FilteredChain) -> BuiltSurface:
        left_out = Counter(chain.removed)
        candidates = _select(chain.quotes, chain.market, left_out)
        result = self._solve_implied_vol.execute(SolveImpliedVolInputData(chain.market, candidates))
        left_out[NO_SOLUTION] += result.without_solution
        left_out[NOT_CONVERGED] += result.not_converged

        by_expiry: defaultdict[date, list[SolvedQuote]] = defaultdict(list)
        for solved in result.solved:
            by_expiry[solved.quote.expiry].append(solved)
        smiles: dict[date, list[SolvedQuote]] = {}
        for expiry in sorted(by_expiry):
            smile = by_expiry[expiry]
            if len(smile) >= MIN_STRIKES_PER_EXPIRY:
                smiles[expiry] = sorted(smile, key=lambda solved: solved.quote.contract.strike)
            else:
                left_out[SPARSE_EXPIRY] += len(smile)

        surface = None
        if len(smiles) >= MIN_EXPIRIES:
            surface = self._interpolator.interpolate(
                [
                    VolatilityPoint(
                        log_moneyness=_log_moneyness(solved.quote.contract, chain.market),
                        time_to_expiry=solved.quote.contract.time_to_expiry,
                        volatility=solved.volatility,
                    )
                    for smile in smiles.values()
                    for solved in smile
                ]
            )
        return BuiltSurface(
            surface=surface,
            smiles=smiles,
            left_out={reason: count for reason, count in left_out.items() if count},
        )


def _log_moneyness(contract: OptionContract, market: MarketInputs) -> float:
    """ln(K / F), with forward price F = S * e^((r - q)T)."""
    growth = (market.rate - market.dividend_yield) * contract.time_to_expiry
    return math.log(contract.strike / market.spot) - growth


def _select(
    quotes: tuple[OptionQuote, ...], market: MarketInputs, left_out: Counter[str]
) -> list[OptionQuote]:
    """Out-of-the-money quotes, at most one per strike and expiry.

    Out-of-the-money options carry the smaller early exercise premium, and each
    strike has just one: the put below the forward price, the call from it upward.
    """
    selected: dict[tuple[date, float], OptionQuote] = {}
    for quote in quotes:
        contract = quote.contract
        wanted = OptionType.CALL if _log_moneyness(contract, market) >= 0 else OptionType.PUT
        key = (quote.expiry, contract.strike)
        if contract.time_to_expiry < MIN_YEARS_TO_EXPIRY:
            left_out[EXPIRING] += 1
        elif contract.option_type is not wanted:
            left_out[IN_THE_MONEY] += 1
        elif key in selected:
            left_out[DUPLICATE] += 1
        else:
            selected[key] = quote
    return list(selected.values())
