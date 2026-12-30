"""Enforces the dependency rule from the README's architecture table.

Imports are read from the source with `ast`, so nothing is executed and imports
hidden inside functions or `TYPE_CHECKING` blocks are checked too.
"""

import ast
import sys
from pathlib import Path

import pytest

PACKAGE = "vol_surface"
ROOT = Path(__file__).parents[1] / "src" / PACKAGE

# Layer -> what it may import besides itself and the standard library.
# `app` is absent because it may import everything.
ALLOWED: dict[str, set[str]] = {
    "domain": {"numpy"},
    "use_cases": {"domain"},
    "interface_adapters": {"use_cases"},
    "data_access": {
        "use_cases",
        "domain",
        "numpy",
        "scipy",
        "yfinance",
        "pandas",
        "sqlite3",
        "vol_native",
    },
    "view": {"interface_adapters", "PySide6", "pyqtgraph", "OpenGL", "numpy"},
}
LAYERS = {*ALLOWED, "app"}

# In the standard library, but an infrastructure detail all the same.
RESTRICTED_STDLIB = {"sqlite3"}


def imported_modules(source: str, module_package: str) -> set[str]:
    """Absolute dotted names imported by `source`, which lives in `module_package`."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = module_package.split(".")
                parent = ".".join(parts[: len(parts) - node.level + 1])
                base = f"{parent}.{base}" if base else parent
            if base == PACKAGE:  # `from vol_surface import view` names the layer in the alias
                names.update(f"{base}.{alias.name}" for alias in node.names)
            else:
                names.add(base)
    return names


def violations(source: str, layer: str, module_package: str) -> list[str]:
    """Imports in `source` that `layer` is not allowed to make."""
    allowed = ALLOWED[layer] | {layer}
    found = []
    for name in sorted(imported_modules(source, module_package)):
        parts = name.split(".")
        if parts[0] == PACKAGE:
            target = parts[1] if len(parts) > 1 else PACKAGE
            ok = target in allowed & LAYERS
        else:
            stdlib = parts[0] in sys.stdlib_module_names and parts[0] not in RESTRICTED_STDLIB
            ok = stdlib or parts[0] in allowed - LAYERS
        if not ok:
            found.append(name)
    return found


def test_every_package_is_a_known_layer() -> None:
    packages = {path.name for path in ROOT.iterdir() if (path / "__init__.py").exists()}
    assert packages == LAYERS


@pytest.mark.parametrize("layer", ALLOWED)
def test_layer_imports_only_what_it_may(layer: str) -> None:
    files = sorted((ROOT / layer).rglob("*.py"))
    assert files, f"no source files found for {layer}"

    problems = []
    for path in files:
        package = ".".join((PACKAGE, *path.parent.relative_to(ROOT).parts))
        for name in violations(path.read_text(encoding="utf-8"), layer, package):
            problems.append(f"{path.relative_to(ROOT)} imports {name}")
    assert not problems, f"{layer} breaks the dependency rule:\n" + "\n".join(problems)


@pytest.mark.parametrize(
    ("layer", "source"),
    [
        ("domain", "import PySide6.QtWidgets"),
        ("domain", "import scipy.stats"),
        ("domain", "import sqlite3"),
        ("domain", "import vol_native"),
        ("domain", "from vol_surface.use_cases import gateways"),
        ("domain", "from vol_surface import view"),
        ("domain", "from ..data_access import demo_gateway"),
        ("domain", "from .. import data_access"),
        ("domain", "def f():\n    import yfinance"),
        ("use_cases", "from vol_surface.data_access.demo_gateway import DemoGateway"),
        ("use_cases", "import pyqtgraph"),
        ("interface_adapters", "from vol_surface.domain.option import OptionContract"),
        ("view", "from vol_surface.use_cases import gateways"),
    ],
)
def test_checker_catches_forbidden_imports(layer: str, source: str) -> None:
    assert violations(source, layer, f"{PACKAGE}.{layer}")


@pytest.mark.parametrize(
    ("layer", "source"),
    [
        ("domain", "import math\nimport numpy as np"),
        ("domain", "from .option import OptionContract"),
        ("use_cases", "from vol_surface.domain.option import OptionContract"),
        ("data_access", "import sqlite3\nfrom ..use_cases.gateways import ChainCache"),
        ("view", "from PySide6.QtWidgets import QWidget"),
    ],
)
def test_checker_accepts_permitted_imports(layer: str, source: str) -> None:
    assert violations(source, layer, f"{PACKAGE}.{layer}") == []
