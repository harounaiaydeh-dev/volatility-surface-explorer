from vol_surface.interface_adapters.build_surface.state import (
    BuildSurfaceState,
    OutlookState,
    SmileState,
)
from vol_surface.interface_adapters.chain_text import Fact
from vol_surface.interface_adapters.check_arbitrage.state import (
    CheckArbitrageState,
    FindingChart,
    FindingState,
    MarkState,
)
from vol_surface.interface_adapters.explain_screen.screens import (
    EXPLAIN,
    describe_arbitrage,
    describe_chain,
    describe_pricing,
    describe_surface,
)
from vol_surface.interface_adapters.load_chain.state import (
    BalanceState,
    ExpiryState,
    LoadChainState,
    QuoteState,
    StrikeState,
)
from vol_surface.interface_adapters.price_option.state import (
    GreekState,
    PriceOptionState,
    ValueState,
)

FACTS = (Fact("Ticker", "ABC"),)


def test_pricing_says_what_the_price_and_delta_mean() -> None:
    greeks = (GreekState("Delta", "-0.3632", "if the stock rises 1.00"),)
    values = ValueState((90, 110), (12, 2), (10, 0), 100, 5.57)
    state = PriceOptionState("5.57", "± 0.01 standard error", greeks, values)
    context = describe_pricing({"Spot price": "100"}, "put", "Monte Carlo", state)
    assert "the put is worth 5.57" in context.about
    assert "rises by 1.00, the put loses 0.3632" in context.about
    assert "Spot price: 100" in context.facts
    assert "Option price: 5.57 ± 0.01 standard error" in context.facts
    assert "Delta: -0.3632 if the stock rises 1.00" in context.facts
    assert "white line today" in context.about
    assert "With the stock at 90.00, worth 12.00 today and 10.00 at expiry" in context.facts


def test_pricing_without_a_price() -> None:
    context = describe_pricing({}, "call", "Black-Scholes", PriceOptionState())
    assert "no price yet" in context.about


def quote(volume: int, open_interest: int) -> QuoteState:
    return QuoteState(volume, open_interest, f"{volume} traded")


def expiry_state(*strikes: StrikeState) -> ExpiryState:
    volume = BalanceState("Many more calls", 1213, 73)
    return ExpiryState("2030-01-18", 1, strikes, (), volume, BalanceState("Level", 950, 410))


def test_chain_finds_the_busiest_strikes() -> None:
    expiry = expiry_state(
        StrikeState(90, call=quote(5, 900), put=quote(70, 10)),
        StrikeState(100, call=quote(1200, 20)),
        StrikeState(110, call=quote(8, 30), put=quote(3, 400)),
    )
    state = LoadChainState(facts=FACTS, spot=101, expiries=(expiry,))
    context = describe_chain(state, expiry, "volume")
    assert "busiest call for 2030-01-18 is the 100.00 strike, with 1,200." in context.about
    assert "busiest put for 2030-01-18 is the 90.00 strike, with 70." in context.about
    assert "Calls still open: 950, most of them at strike 90.00 with 900" in context.facts
    assert "The heading says: Many more calls" in context.facts
    held = describe_chain(state, expiry, "open interest")
    assert "400" in held.about
    assert "The heading says: Level" in held.facts


def test_chain_without_puts() -> None:
    expiry = expiry_state(StrikeState(100, call=quote(1, 1)))
    context = describe_chain(LoadChainState(facts=FACTS, spot=100), expiry, "volume")
    assert "There are no puts with a reliable price" in context.facts


def smile(label: str, *volatilities: float, outlook: float | None = 20) -> SmileState:
    strikes = tuple(float(100 + 10 * i) for i in range(len(volatilities)))
    return SmileState(
        label=label,
        years=1,
        log_moneyness=(0.0,) * len(strikes),
        strikes=strikes,
        volatilities=volatilities,
        outlook=None if outlook is None else OutlookState(outlook, 80, 120),
        title="",
        volatility_text=f"{label} volatility.",
        range_text=f"{label} range.",
    )


def surface_about(*smiles: SmileState, shown: str) -> str:
    return describe_surface(BuildSurfaceState(smiles=smiles), smiles[0], shown, None).about


def test_smile_says_which_end_is_dearer() -> None:
    assert "Protection against a fall" in surface_about(smile("A", 30, 20, 18), shown="smile")
    assert "unusual" in surface_about(smile("A", 18, 20, 30), shown="smile")
    assert "much alike" in surface_about(smile("A", 20, 15, 20.5), shown="smile")


def test_term_says_which_way_volatility_goes() -> None:
    near = smile("A", 1, 1, 1, outlook=20)
    assert "calm market" in surface_about(near, smile("B", 1, 1, 1, outlook=25), shown="term")
    assert "swings soon" in surface_about(near, smile("B", 1, 1, 1, outlook=15), shown="term")
    assert "hardly" in surface_about(near, smile("B", 1, 1, 1, outlook=20.5), shown="term")
    unknown = smile("B", 1, 1, 1, outlook=None)
    assert "It goes" not in surface_about(near, unknown, shown="term")


def test_range_and_comparison_are_described() -> None:
    first, second = smile("A", *range(30, 10, -1)), smile("B", 30, 20)
    state = BuildSurfaceState(facts=FACTS, smiles=(first, second))
    assert "A range." in describe_surface(state, first, "term", None).about
    context = describe_surface(state, first, "smile", second)
    assert "blue line is B" in context.about
    points = [fact for fact in context.facts if fact.startswith("Expiry A, strike")]
    assert len(points) == 7  # a selection of the 20, from the first to the last
    assert "30.0%" in points[0] and "11.0%" in points[-1]
    assert "Expiry B, strike 110.00: 20.0% volatility" in context.facts


def test_arbitrage_explains_the_chosen_problem() -> None:
    chart = FindingChart("Strike", (), (), MarkState(0, 0, ""), "", 0)
    findings = tuple(
        FindingState(f"{i}.00", "per share", f"Bad {i}", f"day {i}", f"Because {i}.", "", chart)
        for i in (1, 2)
    )
    context = describe_arbitrage(CheckArbitrageState(facts=FACTS, findings=findings), 1)
    assert "The chosen problem: bad 2. Because 2." in context.about
    assert "Another problem: Bad 1 (day 1, 1.00 per share)" in context.facts


def test_arbitrage_without_problems() -> None:
    state = CheckArbitrageState(facts=FACTS, title="No problems", detail="All is well.")
    assert "No problems. All is well." in describe_arbitrage(state, None).about


def test_every_ticker_screen_can_be_explained_before_it_has_data() -> None:
    for context in (
        describe_chain(LoadChainState(), None, "volume"),
        describe_surface(BuildSurfaceState(), None, "smile", None),
        describe_arbitrage(CheckArbitrageState(), None),
    ):
        assert "Load a ticker" in context.about


def test_every_screen_has_questions_to_ask() -> None:
    for context in (
        describe_pricing({}, "call", "Black-Scholes", PriceOptionState()),
        describe_chain(LoadChainState(), None, "volume"),
        describe_surface(BuildSurfaceState(), None, "smile", None),
        describe_arbitrage(CheckArbitrageState(), None),
    ):
        assert context.questions[0] == EXPLAIN
        assert len(set(context.questions)) == 3
        assert context.about.count("\n\n") == 1  # what the screen is for, then what is on it
