import sys

import pytest

from vol_surface.app.main import LANGUAGE_MODEL, build_american_tree, parse_args
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree

ADAPTER = "vol_surface.data_access.native_binomial_tree"


def test_demo_is_off_by_default() -> None:
    assert parse_args([]).demo is False


def test_demo_flag() -> None:
    assert parse_args(["--demo"]).demo is True


def test_uses_the_cpp_tree_if_it_is_installed() -> None:
    pytest.importorskip("vol_native", reason="the C++ package is not installed")
    assert type(build_american_tree(500)).__name__ == "NativeBinomialTree"


def test_uses_the_python_tree_without_the_cpp_package(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, ADAPTER, raising=False)
    monkeypatch.setitem(sys.modules, "vol_native", None)  # makes importing it fail
    assert isinstance(build_american_tree(500), BinomialTree)


def test_both_trees_use_the_number_of_steps_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    put, market = OptionContract(100, 1, OptionType.PUT), MarketInputs(100, 0.05)
    expected = BinomialTree(50).price(put, market, 0.2).value
    assert build_american_tree(50).price(put, market, 0.2).value == pytest.approx(expected)
    monkeypatch.delitem(sys.modules, ADAPTER, raising=False)
    monkeypatch.setitem(sys.modules, "vol_native", None)
    assert build_american_tree(50).price(put, market, 0.2).value == expected


def test_language_model_can_be_chosen() -> None:
    assert parse_args([]).ai_model == LANGUAGE_MODEL
    assert parse_args(["--ai-model", "tiny"]).ai_model == "tiny"
