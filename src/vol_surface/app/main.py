"""Entry point: parses arguments, wires the layers together and starts Qt."""

import argparse
import sys
from collections.abc import Sequence

from PySide6.QtWidgets import QApplication

from vol_surface.view.main_window import MainWindow


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="vol_surface", description="Volatility Surface Explorer")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use offline sample data (no effect until the demo gateway exists, Milestone 4)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    parse_args(argv)
    app = QApplication(sys.argv[:1])
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
