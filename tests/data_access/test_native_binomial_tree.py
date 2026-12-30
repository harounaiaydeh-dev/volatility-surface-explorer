"""Skipped if the C++ package is not installed."""

import math

import pytest

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree

pytest.importorskip("vol_native", reason="the C++ package is not installed")

from vol_surface.data_access.native_binomial_tree import NativeBinomialTree

MARKET = MarketInputs(spot=95, rate=0.05, dividend_yield=0.02)  # all different, to catch swaps


@pytest.mark.parametrize("early_exercise", [True, False])
@pytest.mark.parametrize("option_type", OptionType)
def test_can_stand_in_for_the_python_tree(option_type: OptionType, early_exercise: bool) -> None:
    contract = OptionContract(105, 0.5, option_type)
    expected = BinomialTree(200, early_exercise).price(contract, MARKET, 0.3)
    actual = NativeBinomialTree(200, early_exercise).price(contract, MARKET, 0.3)
    assert actual.value == pytest.approx(expected.value, rel=0, abs=1e-9)
    assert actual.standard_error is None


def test_has_the_same_defaults() -> None:
    put = OptionContract(105, 0.5, OptionType.PUT)
    expected = BinomialTree().price(put, MARKET, 0.3).value
    assert NativeBinomialTree().price(put, MARKET, 0.3).value == pytest.approx(expected, abs=1e-9)


def test_rejects_too_few_steps() -> None:
    with pytest.raises(ValueError, match="steps"):
        NativeBinomialTree(steps=0)


@pytest.mark.parametrize("bad", [0.0, -0.2, math.nan, math.inf])
def test_rejects_bad_volatility(bad: float) -> None:
    with pytest.raises(ValueError, match="volatility"):
        NativeBinomialTree().price(OptionContract(100, 1, OptionType.CALL), MARKET, bad)
