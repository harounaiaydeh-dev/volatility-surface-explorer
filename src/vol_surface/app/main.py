"""Entry point: parses arguments, wires the layers together and starts Qt."""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from vol_surface.data_access.cached_gateway import CachedGateway
from vol_surface.data_access.demo_gateway import DEMO_TICKER, DemoGateway
from vol_surface.data_access.ollama_model import OllamaModel
from vol_surface.data_access.scipy_interpolator import ScipyInterpolator
from vol_surface.data_access.sqlite_chain_cache import SqliteChainCache
from vol_surface.data_access.yfinance_gateway import YFinanceGateway
from vol_surface.domain.arbitrage.butterfly import ButterflyCheck
from vol_surface.domain.arbitrage.calendar_spread import CalendarCheck
from vol_surface.domain.arbitrage.spread_width import SpreadWidthCheck
from vol_surface.domain.arbitrage.strike_order import StrikeOrderCheck
from vol_surface.domain.filters.arbitrage_bounds import ArbitrageBoundsFilter
from vol_surface.domain.filters.liquidity import LiquidityFilter
from vol_surface.domain.filters.spread import SpreadFilter
from vol_surface.domain.pricing.binomial_tree import BinomialTree
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.bounds import american_price_bounds
from vol_surface.domain.pricing.monte_carlo import MonteCarlo
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PricingModel
from vol_surface.domain.pricing.tree_greeks import TreeGreeks
from vol_surface.domain.solvers.bisection import BisectionSolver
from vol_surface.interface_adapters.build_surface.controller import BuildSurfaceController
from vol_surface.interface_adapters.build_surface.presenter import BuildSurfacePresenter
from vol_surface.interface_adapters.build_surface.state import BuildSurfaceState
from vol_surface.interface_adapters.check_arbitrage.controller import CheckArbitrageController
from vol_surface.interface_adapters.check_arbitrage.presenter import CheckArbitragePresenter
from vol_surface.interface_adapters.check_arbitrage.state import CheckArbitrageState
from vol_surface.interface_adapters.explain_screen.controller import ExplainScreenController
from vol_surface.interface_adapters.explain_screen.presenter import ExplainScreenPresenter
from vol_surface.interface_adapters.explain_screen.state import ExplainScreenState
from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.presenter import LoadChainPresenter
from vol_surface.interface_adapters.load_chain.state import LoadChainState
from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.interface_adapters.price_option.presenter import PriceOptionPresenter
from vol_surface.interface_adapters.price_option.state import PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.build_surface.interactor import BuildSurfaceInteractor
from vol_surface.use_cases.check_arbitrage.interactor import CheckArbitrageInteractor
from vol_surface.use_cases.explain_screen.interactor import ExplainScreenInteractor
from vol_surface.use_cases.filtered_chain import FilteredChainLoader
from vol_surface.use_cases.gateways import LanguageModel, OptionsChainGateway
from vol_surface.use_cases.load_chain.interactor import LoadChainInteractor
from vol_surface.use_cases.price_option.interactor import PriceOptionInteractor
from vol_surface.use_cases.solve_implied_vol.interactor import SolveImpliedVolInteractor
from vol_surface.use_cases.surface_builder import SurfaceBuilder
from vol_surface.view.arbitrage_view import ArbitrageView
from vol_surface.view.chain_view import ChainView
from vol_surface.view.explain_panel import ExplainPanel
from vol_surface.view.main_window import MainWindow
from vol_surface.view.pricing_view import PricingView
from vol_surface.view.shared_ticker import SharedTicker
from vol_surface.view.style import apply_theme
from vol_surface.view.surface_view import SurfaceView

INTEREST_RATE = 0.04  # annual; change this if market rates move a lot
CACHE_MAX_AGE = timedelta(minutes=15)

EXAMPLE_TICKERS = ("AAPL", "SPY", "NVDA", "TSLA")  # with many options, traded all day

PRICING_TREE_STEPS = 500

# Finding one volatility takes about 20 prices. With this many steps it is right to within
# about 0.05 percentage points, which is far less than the bid-ask spread leaves open.
SURFACE_TREE_STEPS = 200
VOLATILITY_TOLERANCE = 1e-6

# Seconds a background calculation runs before the window gets a turn. Drawing takes many
# turns, so with Python's default of 0.005 the window freezes while a surface is built.
THREAD_TURN = 0.0001

# The best explanations of those tried that still fit on a computer with 8 GB of memory.
LANGUAGE_MODEL = "qwen3.5:4b"


def now() -> datetime:
    return datetime.now(UTC)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="vol_surface", description="Volatility Surface Explorer")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use offline sample data",
    )
    parser.add_argument(
        "--ai-model",
        default=LANGUAGE_MODEL,
        metavar="NAME",
        help="the Ollama model that explains the screens (default: %(default)s)",
    )
    return parser.parse_args(argv)


def build_american_tree(steps: int) -> PricingModel:
    """The C++ version if it is installed, otherwise the Python one. Both give the same prices."""
    try:
        from vol_surface.data_access.native_binomial_tree import NativeBinomialTree
    except ImportError:
        return BinomialTree(steps)
    return NativeBinomialTree(steps)


# The same random numbers for every stock price, or the line through the prices would shake.
_SEED = 1


def build_pricing_view() -> PricingView:
    black_scholes, monte_carlo = BlackScholes(), MonteCarlo(seed=_SEED)
    american_tree = build_american_tree(PRICING_TREE_STEPS)
    models: dict[str, PricingModel] = {
        "Black-Scholes": black_scholes,
        "Monte Carlo": monte_carlo,
        "American tree": american_tree,
    }
    greeks_calculators: dict[str, GreeksCalculator] = {
        "Black-Scholes": black_scholes,
        "Monte Carlo": monte_carlo,
        "American tree": TreeGreeks(american_tree, PRICING_TREE_STEPS),
    }
    view_model = ViewModel(PriceOptionState())
    interactor = PriceOptionInteractor(
        presenter=PriceOptionPresenter(view_model),
        models=models,
        greeks_calculators=greeks_calculators,
    )
    return PricingView(PriceOptionController(interactor), view_model, list(models))


def build_live_gateway(cache_path: Path) -> OptionsChainGateway:
    return CachedGateway(YFinanceGateway(now), SqliteChainCache(cache_path), CACHE_MAX_AGE, now)


def build_loader(gateway: OptionsChainGateway) -> FilteredChainLoader:
    filters = [LiquidityFilter(), SpreadFilter(), ArbitrageBoundsFilter(american_price_bounds)]
    return FilteredChainLoader(gateway, filters, INTEREST_RATE)


def build_chain_view(gateway: OptionsChainGateway, ticker: SharedTicker) -> ChainView:
    view_model = ViewModel(LoadChainState())
    interactor = LoadChainInteractor(LoadChainPresenter(view_model), build_loader(gateway), now)
    return ChainView(LoadChainController(interactor), view_model, ticker)


def build_surface_builder() -> SurfaceBuilder:
    # Bisection, because the tree has no vega for Newton's method to use.
    solver = BisectionSolver(
        build_american_tree(SURFACE_TREE_STEPS), VOLATILITY_TOLERANCE, american_price_bounds
    )
    return SurfaceBuilder(SolveImpliedVolInteractor(solver), ScipyInterpolator())


def build_surface_view(gateway: OptionsChainGateway, ticker: SharedTicker) -> SurfaceView:
    view_model = ViewModel(BuildSurfaceState())
    interactor = BuildSurfaceInteractor(
        presenter=BuildSurfacePresenter(view_model),
        loader=build_loader(gateway),
        builder=build_surface_builder(),
        clock=now,
    )
    return SurfaceView(BuildSurfaceController(interactor), view_model, ticker)


def build_arbitrage_view(gateway: OptionsChainGateway, ticker: SharedTicker) -> ArbitrageView:
    view_model = ViewModel(CheckArbitrageState())
    interactor = CheckArbitrageInteractor(
        presenter=CheckArbitragePresenter(view_model),
        loader=build_loader(gateway),
        quote_checks=[StrikeOrderCheck(), SpreadWidthCheck(), ButterflyCheck()],
        builder=build_surface_builder(),
        calendar_check=CalendarCheck(),
        clock=now,
    )
    return ArbitrageView(CheckArbitrageController(interactor), view_model, ticker)


def build_explain_panel(model: LanguageModel) -> ExplainPanel:
    view_model = ViewModel(ExplainScreenState())
    interactor = ExplainScreenInteractor(ExplainScreenPresenter(view_model), model)
    return ExplainPanel(ExplainScreenController(interactor), view_model)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    sys.setswitchinterval(THREAD_TURN)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("volatility-surface-explorer")
    apply_theme(app)
    gateway: OptionsChainGateway
    if args.demo:
        gateway, ticker = DemoGateway(now), SharedTicker(DEMO_TICKER, [DEMO_TICKER])
    else:
        cache_folder = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.CacheLocation
        )
        gateway = build_live_gateway(Path(cache_folder) / "chains.sqlite")
        ticker = SharedTicker(examples=EXAMPLE_TICKERS)

    window = MainWindow(build_explain_panel(OllamaModel(args.ai_model)))
    window.add_screen(build_pricing_view(), "Price")
    for title, screen in (
        ("Chain", build_chain_view(gateway, ticker)),
        ("Surface", build_surface_view(gateway, ticker)),
        ("Arbitrage", build_arbitrage_view(gateway, ticker)),
    ):
        window.add_screen(screen, title, screen.bar)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
