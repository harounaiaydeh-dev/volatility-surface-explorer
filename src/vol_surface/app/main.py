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
from vol_surface.data_access.sqlite_chain_cache import SqliteChainCache
from vol_surface.data_access.yfinance_gateway import YFinanceGateway
from vol_surface.domain.filters.arbitrage_bounds import ArbitrageBoundsFilter
from vol_surface.domain.filters.liquidity import LiquidityFilter
from vol_surface.domain.filters.spread import SpreadFilter
from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.monte_carlo import MonteCarlo
from vol_surface.domain.pricing.pricing_model import PricingModel
from vol_surface.interface_adapters.load_chain.controller import LoadChainController
from vol_surface.interface_adapters.load_chain.presenter import LoadChainPresenter
from vol_surface.interface_adapters.load_chain.state import LoadChainState
from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.interface_adapters.price_option.presenter import PriceOptionPresenter
from vol_surface.interface_adapters.price_option.state import PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.gateways import OptionsChainGateway
from vol_surface.use_cases.load_chain.interactor import LoadChainInteractor
from vol_surface.use_cases.price_option.interactor import PriceOptionInteractor
from vol_surface.view.chain_view import ChainView
from vol_surface.view.main_window import MainWindow
from vol_surface.view.pricing_view import PricingView

INTEREST_RATE = 0.04  # annual; change this if market rates move a lot
CACHE_MAX_AGE = timedelta(minutes=15)


def now() -> datetime:
    return datetime.now(UTC)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="vol_surface", description="Volatility Surface Explorer")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use offline sample data",
    )
    return parser.parse_args(argv)


def build_pricing_view() -> PricingView:
    black_scholes = BlackScholes()
    models: dict[str, PricingModel] = {
        "Black-Scholes": black_scholes,
        "Monte Carlo": MonteCarlo(),
    }
    view_model = ViewModel(PriceOptionState())
    interactor = PriceOptionInteractor(
        presenter=PriceOptionPresenter(view_model),
        models=models,
        greeks_calculators={"Black-Scholes": black_scholes},
        default_greeks="Black-Scholes",
    )
    return PricingView(PriceOptionController(interactor), view_model, list(models))


def build_live_gateway(cache_path: Path) -> OptionsChainGateway:
    return CachedGateway(YFinanceGateway(now), SqliteChainCache(cache_path), CACHE_MAX_AGE, now)


def build_chain_view(gateway: OptionsChainGateway, starting_ticker: str = "") -> ChainView:
    view_model = ViewModel(LoadChainState())
    interactor = LoadChainInteractor(
        presenter=LoadChainPresenter(view_model),
        gateway=gateway,
        filters=[LiquidityFilter(), SpreadFilter(), ArbitrageBoundsFilter()],
        rate=INTEREST_RATE,
        clock=now,
    )
    return ChainView(LoadChainController(interactor), view_model, starting_ticker)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("volatility-surface-explorer")
    if args.demo:
        chain_view = build_chain_view(DemoGateway(now), DEMO_TICKER)
    else:
        cache_folder = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.CacheLocation
        )
        chain_view = build_chain_view(build_live_gateway(Path(cache_folder) / "chains.sqlite"))

    window = MainWindow()
    window.tabs.addTab(build_pricing_view(), "Pricing")
    window.tabs.addTab(chain_view, "Options chain")
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
