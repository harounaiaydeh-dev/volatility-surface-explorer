"""Formats loaded options chains for the chain screen."""

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from datetime import date

from vol_surface.interface_adapters.chain_text import (
    LOAD_MESSAGES,
    MARKET_CLOSED_HINT,
    describe_age,
    describe_left_out,
    format_date,
    market_facts,
    usage_fact,
)
from vol_surface.interface_adapters.load_chain.state import (
    BalanceState,
    ExpiryState,
    LoadChainState,
    QuoteState,
    StrikeState,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.filtered_chain import LoadProblem
from vol_surface.use_cases.load_chain.output_boundary import LoadChainOutputBoundary
from vol_surface.use_cases.load_chain.output_data import (
    LoadChainOutputData,
    QuoteOutputData,
)

_LEVEL = 1.1  # up to 10% more of one type is close enough to call it level
_TWICE = 1.95  # from here on, "times" says it better than a percentage


def _row(quote: QuoteOutputData) -> tuple[str, ...]:
    return (
        quote.option_type.capitalize(),
        f"{quote.strike:,.2f}",
        f"{quote.bid:,.2f}",
        f"{quote.ask:,.2f}",
        f"{quote.volume:,}",
        f"{quote.open_interest:,}",
    )


def _quote_state(quote: QuoteOutputData | None) -> QuoteState | None:
    if quote is None:
        return None
    return QuoteState(
        volume=quote.volume,
        open_interest=quote.open_interest,
        summary=(
            f"{quote.option_type.capitalize()}: {quote.bid:,.2f} bid, {quote.ask:,.2f} ask, "
            f"{quote.volume:,} traded, {quote.open_interest:,} open"
        ),
    )


def _compare(calls: int, puts: int) -> str:
    """Which type there is more of, in words. Not for two zeros."""
    many, few = ("calls", "puts") if calls >= puts else ("puts", "calls")
    more, fewer = max(calls, puts), min(calls, puts)
    if not fewer:
        return f"Only {many}, no {few}"
    ratio = more / fewer
    if ratio < _LEVEL:
        return "Calls and puts are almost level"
    if ratio < _TWICE:
        return f"{ratio - 1:.0%} more {many} than {few}"
    times = f"{ratio:.1f}".removesuffix(".0") if ratio < 10 else f"{ratio:,.0f}"
    return f"{'Twice' if times == '2' else f'{times} times'} as many {many} as {few}"


def _balance(
    quotes: Iterable[QuoteOutputData], count: Callable[[QuoteOutputData], int], nothing: str
) -> BalanceState:
    totals = {"call": 0, "put": 0}
    for quote in quotes:
        totals[quote.option_type] += count(quote)
    calls, puts = totals["call"], totals["put"]
    return BalanceState(_compare(calls, puts) if calls or puts else nothing, calls, puts)


def _expiry_state(expiry: date, quotes: Sequence[QuoteOutputData]) -> ExpiryState:
    pairs: defaultdict[float, dict[str, QuoteOutputData]] = defaultdict(dict)
    for quote in quotes:
        pairs[quote.strike][quote.option_type] = quote
    return ExpiryState(
        label=format_date(expiry),
        years=quotes[0].years,
        strikes=tuple(
            StrikeState(strike, _quote_state(pair.get("call")), _quote_state(pair.get("put")))
            for strike, pair in sorted(pairs.items())
        ),
        rows=tuple(_row(quote) for quote in quotes),
        volume=_balance(quotes, lambda quote: quote.volume, "Nothing has been traded"),
        open_interest=_balance(quotes, lambda quote: quote.open_interest, "No contracts are open"),
    )


def _by_expiry(quotes: Iterable[QuoteOutputData]) -> tuple[ExpiryState, ...]:
    grouped: defaultdict[date, list[QuoteOutputData]] = defaultdict(list)
    for quote in quotes:
        grouped[quote.expiry].append(quote)
    return tuple(_expiry_state(expiry, grouped[expiry]) for expiry in sorted(grouped))


class LoadChainPresenter(LoadChainOutputBoundary):
    def __init__(self, view_model: ViewModel[LoadChainState]) -> None:
        self._view_model = view_model

    def present_success(self, output_data: LoadChainOutputData) -> None:
        hint = "" if output_data.quotes else MARKET_CLOSED_HINT
        self._view_model.update(
            LoadChainState(
                facts=(
                    *market_facts(
                        output_data.ticker,
                        output_data.spot,
                        output_data.rate,
                        output_data.dividend_yield,
                    ),
                    usage_fact("Quotes kept", len(output_data.quotes), output_data.removed),
                ),
                notice=describe_age(output_data.age, output_data.is_offline_copy),
                detail=" ".join(filter(None, (describe_left_out(output_data.removed), hint))),
                spot=output_data.spot,
                expiries=_by_expiry(output_data.quotes),
            )
        )

    def present_failure(self, ticker: str, problem: LoadProblem) -> None:
        self._view_model.update(LoadChainState(error=LOAD_MESSAGES[problem].format(ticker=ticker)))
