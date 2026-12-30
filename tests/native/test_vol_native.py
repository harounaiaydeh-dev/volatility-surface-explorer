"""Checks the C++ package on its own. Skipped if it is not installed."""

import math
import time
from itertools import product
from threading import Event, Thread

import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree

vol_native = pytest.importorskip("vol_native", reason="the C++ package is not installed")

INPUTS = {
    "spot": 100,
    "strike": 100,
    "years": 1,
    "rate": 0.05,
    "dividend_yield": 0,
    "volatility": 0.2,
    "is_call": False,
    "steps": 500,
    "early_exercise": True,
}

# (strike, expiry, rate, dividend yield, volatility), including the extremes a solver tries
CASES = list(
    product([80.0, 100.0, 125.0], [0.02, 2.0], [-0.01, 0.05], [0.0, 0.03], [1e-6, 0.1, 0.6, 20.0])
)


@pytest.mark.parametrize("early_exercise", [True, False])
@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(("k", "t", "r", "q", "vol"), CASES)
def test_gives_the_same_price_as_python(
    k: float,
    t: float,
    r: float,
    q: float,
    vol: float,
    option_type: OptionType,
    early_exercise: bool,
) -> None:
    expected = BinomialTree(300, early_exercise).price(
        OptionContract(k, t, option_type), MarketInputs(100, r, q), vol
    )
    actual = vol_native.binomial_price(
        spot=100,
        strike=k,
        years=t,
        rate=r,
        dividend_yield=q,
        volatility=vol,
        is_call=option_type is OptionType.CALL,
        steps=300,
        early_exercise=early_exercise,
    )
    assert actual == pytest.approx(expected.value, rel=0, abs=1e-9)


@pytest.mark.parametrize("steps", [1, 2, 5_000])
def test_same_price_for_any_number_of_steps(steps: int) -> None:
    put = OptionContract(100, 1, OptionType.PUT)
    expected = BinomialTree(steps).price(put, MarketInputs(100, 0.05), 0.2).value
    assert vol_native.binomial_price(**{**INPUTS, "steps": steps}) == pytest.approx(
        expected, rel=0, abs=1e-9
    )


def test_known_american_put() -> None:
    assert vol_native.binomial_price(**INPUTS) == pytest.approx(6.09, abs=0.005)


@pytest.mark.parametrize(
    ("name", "bad"),
    [
        *product(["spot", "strike", "years", "volatility"], [0.0, -1.0, math.nan, math.inf]),
        *product(["rate", "dividend_yield"], [math.nan, math.inf]),
        ("volatility", 50.0),  # too high for 500 steps
        ("steps", 0),
        ("steps", -1),
    ],
)
def test_rejects_inputs_that_make_no_sense(name: str, bad: float) -> None:
    with pytest.raises(ValueError, match=r"must be|too high"):
        vol_native.binomial_price(**{**INPUTS, name: bad})


@pytest.mark.parametrize(
    "changes", [{"rate": -1e6}, {"rate": -1e5}, {"dividend_yield": -1e4}, {"spot": 1e308}]
)
def test_never_returns_a_price_built_on_infinity(changes: dict[str, float]) -> None:
    with pytest.raises(OverflowError):
        vol_native.binomial_price(**{**INPUTS, **changes})


def test_inputs_must_be_named() -> None:
    with pytest.raises(TypeError):
        vol_native.binomial_price(*INPUTS.values())


def test_says_which_compiler_built_it() -> None:
    assert vol_native.compiler


def test_many_short_calls_are_quick_while_another_thread_is_busy() -> None:
    """Giving way on every call means queueing for the next turn thousands of times."""
    stop = Event()

    def keep_busy() -> None:
        while not stop.is_set():
            pass

    other = Thread(target=keep_busy)
    other.start()
    try:
        start = time.perf_counter()
        for _ in range(3_000):
            vol_native.binomial_price(**{**INPUTS, "steps": 200})
        elapsed = time.perf_counter() - start
    finally:
        stop.set()
        other.join()
    assert elapsed < 2  # several times that if every call gives way
