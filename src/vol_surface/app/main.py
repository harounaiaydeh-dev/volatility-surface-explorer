"""Entry point: parses arguments, wires the layers together and starts Qt."""

import argparse
import sys
from collections.abc import Sequence

from PySide6.QtWidgets import QApplication

from vol_surface.domain.pricing.black_scholes import BlackScholes
from vol_surface.domain.pricing.monte_carlo import MonteCarlo
from vol_surface.domain.pricing.pricing_model import PricingModel
from vol_surface.interface_adapters.price_option.controller import PriceOptionController
from vol_surface.interface_adapters.price_option.presenter import PriceOptionPresenter
from vol_surface.interface_adapters.price_option.state import PriceOptionState
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.price_option.interactor import PriceOptionInteractor
from vol_surface.view.main_window import MainWindow
from vol_surface.view.pricing_view import PricingView


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="vol_surface", description="Volatility Surface Explorer")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use offline sample data (no effect until the demo gateway exists, Milestone 4)",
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


def main(argv: Sequence[str] | None = None) -> int:
    parse_args(argv)
    app = QApplication(sys.argv[:1])
    window = MainWindow()
    window.tabs.addTab(build_pricing_view(), "Pricing")
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
