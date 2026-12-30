"""Says in words what each screen shows.

The sentences are the explanation for users without a language model. With one, it gets
the same sentences and figures, so everything it needs has been worked out already.
"""

from collections.abc import Mapping, Sequence
from typing import TypeVar

from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState, SmileState
from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.interface_adapters.check_arbitrage.state import CheckArbitrageState, FindingState
from vol_surface.interface_adapters.explain_screen.state import ScreenContext
from vol_surface.interface_adapters.load_chain.state import (
    ExpiryState,
    LoadChainState,
    QuoteState,
)
from vol_surface.interface_adapters.price_option.state import PriceOptionState

Item = TypeVar("Item")

_OPTIONS = (
    "A call is the right to buy the stock at the strike price, and a put the right to sell it "
    "there, until the option expires."
)
_VOLATILITY = (
    "Implied volatility is how much the stock would have to swing, per year, to justify an "
    "option's price. Dearer options have a higher one."
)
EXPLAIN = "Explain what I am looking at"
_LOAD = "Load a ticker to see this screen explained with its own figures."


def _context(
    screen: str,
    about: Sequence[str],
    facts: Sequence[str],
    questions: Sequence[str],
    background: str,
) -> ScreenContext:
    """Leaves out empty sentences and facts. The first of `about` gets its own paragraph."""
    first, *rest = filter(None, about)
    return ScreenContext(
        screen,
        "\n\n".join(filter(None, (first, " ".join(rest)))),
        tuple(filter(None, facts)),
        background,
        (EXPLAIN, *questions),
    )


def _facts(facts: Sequence[Fact]) -> list[str]:
    return [f"{fact.name}: {fact.value}" for fact in facts]


def _spread(items: Sequence[Item], count: int) -> list[Item]:
    """At most `count` of the items, evenly spaced, with the first and the last."""
    if len(items) <= count:
        return list(items)
    return [items[round(i * (len(items) - 1) / (count - 1))] for i in range(count)]


# --- Pricing ---

_PRICING_QUESTIONS = (
    "What do Delta, Gamma and Theta mean?",
    "How do the three models differ?",
)

_PRICING_BACKGROUND = """\
Delta is how much the option's price moves when the stock rises by 1.00. It is positive for \
calls and negative for puts. Gamma is how much delta itself moves when the stock rises by 1.00. \
Vega is the price change when volatility rises by one percentage point. Both kinds of option \
gain from more volatility, because the buyer's loss is limited to the price paid. Theta is what \
the option gains or loses each day while nothing else changes. It is usually negative, because \
less time is left for a favourable move. Rho is the price change when the interest rate rises by \
one percentage point.
Black-Scholes is a formula for European options, which can only be exercised on the expiry date. \
Monte Carlo averages many simulated futures for the same kind of option, so its price has a \
standard error. The American tree allows exercising on any day before expiry, which can make the \
option worth slightly more."""


def describe_pricing(
    inputs: Mapping[str, str], option_type: str, model: str, state: PriceOptionState
) -> ScreenContext:
    """`inputs` has the form's texts by their labels."""
    about = [f"This screen prices one option. {_OPTIONS}"]
    facts = [f"Option type: {option_type}", f"Pricing model: {model}"]
    facts += [f"{label}: {text}" for label, text in inputs.items()]
    if state.price:
        about.append(f"With these inputs, the {option_type} is worth {state.price} per share.")
        facts.append(f"Option price: {state.price} {state.standard_error}".rstrip())
        facts += [f"{greek.name}: {greek.value} {greek.meaning}" for greek in state.greeks]
        delta = next((greek.value for greek in state.greeks if greek.name == "Delta"), None)
        if delta is not None:
            change = f"loses {delta[1:]}" if delta.startswith("-") else f"gains {delta.lstrip('+')}"
            about.append(f"If the stock rises by 1.00, the {option_type} {change}, roughly.")
        about.append(
            "The figures at the bottom show how the price reacts when one thing changes and the "
            "rest stays the same."
        )
        if state.values is not None:
            about.append(
                f"The chart shows what the {option_type} is worth at other stock prices: the "
                "white line today, and the orange line on the expiry date."
            )
            points = zip(
                state.values.spots, state.values.today, state.values.at_expiry, strict=True
            )
            facts += [
                f"With the stock at {spot:,.2f}, worth {today:,.2f} today "
                f"and {later:,.2f} at expiry"
                for spot, today, later in _spread(list(points), 5)
            ]
    else:
        about.append("There is no price yet, because some inputs cannot be used.")
        facts.append("No price: some inputs are missing or cannot be used.")
    return _context("Pricing", about, facts, _PRICING_QUESTIONS, _PRICING_BACKGROUND)


# --- Options chain ---

_CHAIN_QUESTIONS = (
    "What does a long bar tell me?",
    "How does open interest differ from volume?",
)

_CHAIN_BACKGROUND = """\
Volume is the number of contracts traded in the latest session. Open interest is the number \
that exist and have not been closed. Much activity at a strike means that many people care about \
that price. It does not say which way the price will go, because every contract has a buyer and a \
seller. The bid is the highest price a buyer offers, and the ask the lowest price a seller \
accepts. A small gap between them means that the option is easy to trade. Calls with low strikes \
and puts with high strikes cost more, because exercising them would pay at once."""


def describe_chain(
    state: LoadChainState, expiry: ExpiryState | None, measure: str
) -> ScreenContext:
    """`measure` is what the chart counts: "volume" or "open interest"."""
    about = [f"This screen lists the options you can trade on a stock. {_OPTIONS}"]
    facts = _facts(state.facts)
    if expiry is None:
        about.append(_LOAD)
        return _context("Options chain", about, facts, _CHAIN_QUESTIONS, _CHAIN_BACKGROUND)

    counted = "contracts traded" if measure == "volume" else "contracts still open"
    about.append(
        "On the chart, calls go up and puts go down from each strike. "
        f"A longer bar means more {counted}."
    )
    facts += [f"The chart shows: {counted}", f"Chosen expiry: {expiry.label}"]
    balance = expiry.volume if measure == "volume" else expiry.open_interest
    facts.append(f"The heading says: {balance.title}")
    calls = [(strike.strike, strike.call) for strike in expiry.strikes if strike.call]
    puts = [(strike.strike, strike.put) for strike in expiry.strikes if strike.put]
    for kind, quotes in (("call", calls), ("put", puts)):
        if not quotes:
            facts.append(f"There are no {kind}s with a reliable price")
            continue
        for name, count in (("traded", _volume), ("still open", _open_interest)):
            strike, busiest = max(quotes, key=lambda item: count(item[1]))
            total = sum(count(quote) for _, quote in quotes)
            facts.append(
                f"{kind.capitalize()}s {name}: {total:,}, most of them at strike {strike:,.2f} "
                f"with {count(busiest):,}"
            )
            if name.startswith("traded") == (measure == "volume"):
                about.append(
                    f"The busiest {kind} for {expiry.label} is the {strike:,.2f} strike, "
                    f"with {count(busiest):,}."
                )
    for near in sorted(expiry.strikes, key=lambda strike: abs(strike.strike - state.spot))[:3]:
        for quote in filter(None, (near.call, near.put)):
            facts.append(f"Strike {near.strike:,.2f}, near the spot price. {quote.summary}")
    facts.append(state.detail)
    return _context("Options chain", about, facts, _CHAIN_QUESTIONS, _CHAIN_BACKGROUND)


def _volume(quote: QuoteState) -> int:
    return quote.volume


def _open_interest(quote: QuoteState) -> int:
    return quote.open_interest


# --- Volatility surface ---

_SURFACE_QUESTIONS = (
    "Why are some strikes dearer than others?",
    "What does the price range tell me?",
)

_SURFACE_BACKGROUND = """\
If all options agreed on how much the stock will swing, the surface would be flat. For stocks, \
low strikes usually have a higher volatility. Puts with low strikes pay out in a crash, and \
many investors buy them as insurance, which makes them dearer. Prices also tend to swing more \
when they fall. A volatility that rises with expiry is normal for calm markets. If the nearest \
expiries have the highest one, the market expects something soon, such as an earnings report. \
The forward price is the spot price adjusted for interest and dividends until the expiry. \
The price range is wider for later dates because there is more time to move. The price should \
end inside it about two times in three, so it ends outside one time in three."""


def describe_surface(
    state: BuildSurfaceState, smile: SmileState | None, shown: str, compared: SmileState | None
) -> ScreenContext:
    """`shown` is the chart beside the surface: "smile" or "term"."""
    about = [_VOLATILITY]
    facts = _facts(state.facts)
    if smile is None:
        about.append(f"This screen draws it for every strike and expiry. {_LOAD}")
        return _context("Volatility surface", about, facts, _SURFACE_QUESTIONS, _SURFACE_BACKGROUND)

    about.append("The surface shows it for every strike and expiry: the higher, the dearer.")
    facts += [f"Chosen expiry: {smile.label}, in {smile.years:.2f} years"]
    if shown == "smile":
        about.append(_slope(smile))
        for one in filter(None, (smile, compared)):
            facts += [
                f"Expiry {one.label}, strike {strike:,.2f}: {volatility:.1f}% volatility"
                for strike, volatility in _spread(
                    list(zip(one.strikes, one.volatilities, strict=True)), 7
                )
            ]
            facts.append(_slope(one))
        if compared is not None:
            about.append(f"The blue line is {compared.label}, for comparison.")
    else:
        about.append("The chart on the right follows it from expiry to expiry.")
        about.append(_trend(state.smiles))
        facts.append("The chart on the right shows volatility by expiry")
    about.append(f"The chart at the bottom shows the price range. {smile.range_text}")
    facts += [smile.volatility_text, smile.range_text, _trend(state.smiles)]
    for one in _spread([one for one in state.smiles if one.outlook], 8):
        assert one.outlook is not None
        facts.append(
            f"Expiry {one.label}: {one.outlook.volatility:.1f}% volatility at the forward "
            f"price, price range {one.outlook.low:,.2f} to {one.outlook.high:,.2f}"
        )
    return _context("Volatility surface", about, facts, _SURFACE_QUESTIONS, _SURFACE_BACKGROUND)


def _slope(smile: SmileState) -> str:
    low, high = smile.volatilities[0], smile.volatilities[-1]
    text = (
        f"For {smile.label}, volatility goes from {low:.1f}% at the lowest strike, "
        f"{smile.strikes[0]:,.2f}, to {high:.1f}% at the highest, {smile.strikes[-1]:,.2f}."
    )
    if low - high > 1:
        return f"{text} Protection against a fall costs more than a bet on a rise."
    if high - low > 1:
        return f"{text} High strikes are the dearer ones, which is unusual for a stock."
    return f"{text} The two ends are priced much alike."


def _trend(smiles: Sequence[SmileState]) -> str:
    known = [(smile.label, smile.outlook.volatility) for smile in smiles if smile.outlook]
    if len(known) < 2:
        return ""
    (first, start), (last, end) = known[0], known[-1]
    text = f"It goes from {start:.1f}% for {first} to {end:.1f}% for {last}"
    if abs(end - start) <= 1:
        return f"{text}, so it hardly depends on the expiry."
    if end > start:
        return f"{text}. Rising with time is normal for a calm market."
    return f"{text}. The market expects the largest swings soon."


# --- Arbitrage ---

_ARBITRAGE_QUESTIONS = (
    "Why would a price be wrong?",
    "Could anyone make money from this?",
)

_ARBITRAGE_BACKGROUND = """\
Arbitrage is a trade that cannot lose money. Three rules are checked on prices. An option that \
always pays at least as much as another must not cost less. Two prices must not differ by more \
than their strikes do. An option must not cost more than a blend of the options with a lower and \
a higher strike. A fourth check is that the total movement expected must not fall for later \
expiries. In practice, such chances vanish within moments, so a finding nearly always means that \
a quote is old or wrong. Trading costs would also take part of the profit. One wrong price often \
breaks several rules at once."""


def describe_arbitrage(state: CheckArbitrageState, finding: int | None) -> ScreenContext:
    """`finding` is the position of the chosen one."""
    about = [
        "This screen looks for option prices that contradict each other. If two prices cannot "
        "both be right, buying one and selling the other would earn money without risk."
    ]
    facts = _facts(state.facts)
    facts += [state.title, state.detail]
    if finding is not None:
        chosen = state.findings[finding]
        problem = f"{chosen.title[0].lower()}{chosen.title[1:]}"
        about.append(f"The chosen problem: {problem}. {chosen.explanation}")
        facts.append(f"Chosen problem: {chosen.title} ({_summary(chosen)}). {chosen.explanation}")
        facts += [
            f"Another problem: {other.title} ({_summary(other)})"
            for position, other in enumerate(state.findings[:8])
            if position != finding
        ]
    elif state.facts:
        about.append(f"{state.title}. {state.detail}")
    else:
        about.append(_LOAD)
    return _context("Arbitrage", about, facts, _ARBITRAGE_QUESTIONS, _ARBITRAGE_BACKGROUND)


def _summary(finding: FindingState) -> str:
    return f"{finding.place}, {finding.amount} {finding.unit}"
