"""Times the binomial tree in Python with NumPy against the one in C++.

Run it from the project folder, with the C++ package installed:

    pip install ./native
    python benchmarks/binomial_tree.py

To draw the chart as well, first run `pip install -e ".[benchmark]"`:

    python benchmarks/binomial_tree.py --chart docs/images/benchmark.png
"""

import argparse
import gc
import math
import platform
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import vol_native

from vol_surface.data_access.native_binomial_tree import NativeBinomialTree
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.pricing_model import PricingModel

STEPS = (100, 500, 1_000, 5_000)
RUNS = 200
LARGEST_DIFFERENCE = 1e-8

PUT = OptionContract(strike=100, time_to_expiry=1, option_type=OptionType.PUT)
MARKET = MarketInputs(spot=100, rate=0.05)
VOLATILITY = 0.2

CARD, GRID, TEXT, MUTED = "#1b1f27", "#323947", "#e9ecf1", "#98a1b0"
NUMPY_COLOUR, CPP_COLOUR = "#c98500", "#2a9d88"


@dataclass(frozen=True, slots=True)
class Result:
    """Middle times for one price, in milliseconds."""

    steps: int
    numpy: float
    cpp: float

    @property
    def speedup(self) -> float:
        return self.numpy / self.cpp


def milliseconds(model: PricingModel) -> float:
    start = time.perf_counter()
    model.price(PUT, MARKET, VOLATILITY)
    return (time.perf_counter() - start) * 1_000


def matching_trees(steps: int) -> tuple[PricingModel, PricingModel]:
    """Both versions, once they are known to agree. A fast wrong answer is worthless."""
    python, cpp = BinomialTree(steps), NativeBinomialTree(steps)
    expected = python.price(PUT, MARKET, VOLATILITY).value
    actual = cpp.price(PUT, MARKET, VOLATILITY).value
    if abs(actual - expected) > LARGEST_DIFFERENCE:
        raise SystemExit(f"prices differ at {steps} steps: {expected} and {actual}")
    return python, cpp


def measure(runs: int) -> list[Result]:
    trees = {steps: matching_trees(steps) for steps in STEPS}
    numpy_times: dict[int, list[float]] = {steps: [] for steps in STEPS}
    cpp_times: dict[int, list[float]] = {steps: [] for steps in STEPS}
    # Everything takes turns, so a slow spell on the computer cannot spoil a single row.
    for _ in range(runs):
        for steps, (python, cpp) in trees.items():
            numpy_times[steps].append(milliseconds(python))
            cpp_times[steps].append(milliseconds(cpp))
    return [
        Result(steps, statistics.median(numpy_times[steps]), statistics.median(cpp_times[steps]))
        for steps in STEPS
    ]


def processor() -> str:
    try:  # Linux gives only the architecture through `platform`
        lines = Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines()
        return next(line.split(":")[1].strip() for line in lines if line.startswith("model name"))
    except (OSError, StopIteration):
        return platform.processor() or platform.machine()


def table(results: list[Result]) -> str:
    rows = ["| Steps | NumPy | C++ | Speedup |", "|------:|------:|----:|--------:|"]
    for r in results:
        rows.append(f"| {r.steps:,} | {r.numpy:.3g} ms | {r.cpp:.3g} ms | {r.speedup:.0f}x |")
    return "\n".join(rows)


def draw_chart(results: list[Result], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    figure, axes = plt.subplots(figsize=(8, 4.5), facecolor=CARD, layout="constrained")
    axes.set_facecolor(CARD)
    steps = [r.steps for r in results]
    for name, times, colour in (
        ("NumPy", [r.numpy for r in results], NUMPY_COLOUR),
        ("C++", [r.cpp for r in results], CPP_COLOUR),
    ):
        axes.plot(steps, times, color=colour, linewidth=2, marker="o", markersize=8)
        axes.annotate(
            f"{name}\n{times[-1]:.3g} ms",
            (steps[-1], times[-1]),
            xytext=(12, 0),
            textcoords="offset points",
            verticalalignment="center",
            color=TEXT,
            fontweight="bold",
            bbox={"facecolor": CARD, "edgecolor": "none", "pad": 2},  # hides the grid behind it
        )
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set_xticks(steps, [f"{count:,}" for count in steps])
    axes.minorticks_off()
    slowest, fastest = max(r.numpy for r in results), min(r.cpp for r in results)
    axes.set_ylim(fastest / 2, 10 ** math.ceil(math.log10(slowest)) * 1.2)
    axes.margins(x=0.08)
    axes.yaxis.set_major_formatter(lambda value, _: f"{value:g} ms")
    axes.set_xlabel("Steps in the tree", color=MUTED)
    axes.set_title(
        "Time to price one American put. Each grid line is 10 times the one below.",
        color=TEXT,
        loc="left",
        pad=14,
    )
    axes.tick_params(colors=MUTED, length=0)
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.spines[:].set_visible(False)
    figure.savefig(path, dpi=200)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare the NumPy and C++ binomial trees.")
    parser.add_argument("--runs", type=int, default=RUNS, help="how often to time each one")
    parser.add_argument("--chart", type=Path, help="where to save a chart")
    args = parser.parse_args()

    gc.disable()  # so that Python does not stop to tidy up in the middle of a run
    results = measure(args.runs)
    print(table(results))
    print()
    print(f"Middle of {args.runs} runs, one thread. Prices agree to {LARGEST_DIFFERENCE:g}.")
    print(f"Processor: {processor()}")
    print(f"System: {platform.system()} {platform.machine()}")
    print(f"Python {platform.python_version()}, NumPy {np.__version__}, {vol_native.compiler}")
    if args.chart:
        draw_chart(results, args.chart)


if __name__ == "__main__":
    main()
