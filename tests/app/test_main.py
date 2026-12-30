import sys

import pytest

from vol_surface.app.main import build_american_tree, parse_args
from vol_surface.domain.pricing.binomial_tree import BinomialTree

ADAPTER = "vol_surface.data_access.native_binomial_tree"


def test_demo_is_off_by_default() -> None:
    assert parse_args([]).demo is False


def test_demo_flag() -> None:
    assert parse_args(["--demo"]).demo is True


def test_uses_the_cpp_tree_if_it_is_installed() -> None:
    pytest.importorskip("vol_native", reason="the C++ package is not installed")
    assert type(build_american_tree()).__name__ == "NativeBinomialTree"


def test_uses_the_python_tree_without_the_cpp_package(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, ADAPTER, raising=False)
    monkeypatch.setitem(sys.modules, "vol_native", None)  # makes importing it fail
    assert isinstance(build_american_tree(), BinomialTree)
