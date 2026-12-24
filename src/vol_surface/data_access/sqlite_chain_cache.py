"""Saves options chains in a local SQLite file."""

import json
import logging
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path

from vol_surface.domain.chain import OptionsChain
from vol_surface.domain.option import OptionContract, OptionQuote, OptionType
from vol_surface.use_cases.gateways import ChainCache

_logger = logging.getLogger(__name__)

# Named for the payload format: change the name when the format changes, and
# chains saved by an older version are simply not found.
_TABLE = "chains_v1"


class SqliteChainCache(ChainCache):
    """Opens a connection per call, so it can be used from any thread."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def get(self, ticker: str) -> OptionsChain | None:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    f"SELECT payload FROM {_TABLE} WHERE ticker = ?", (ticker,)
                ).fetchone()
            return None if row is None else _decode(row[0])
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
            _logger.warning("Could not read the chain cache", exc_info=True)
            return None

    def put(self, chain: OptionsChain) -> None:
        try:
            with self._connect() as connection:
                connection.execute(
                    f"INSERT OR REPLACE INTO {_TABLE} VALUES (?, ?)", (chain.ticker, _encode(chain))
                )
        except (sqlite3.Error, OSError):
            _logger.warning("Could not write the chain cache", exc_info=True)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as connection, connection:
            connection.execute(
                f"CREATE TABLE IF NOT EXISTS {_TABLE} (ticker TEXT PRIMARY KEY, payload TEXT)"
            )
            yield connection


def _encode(chain: OptionsChain) -> str:
    return json.dumps(
        {
            "ticker": chain.ticker,
            "spot": chain.spot,
            "dividend_yield": chain.dividend_yield,
            "fetched_at": chain.fetched_at.isoformat(),
            "quotes": [
                [
                    quote.contract.strike,
                    quote.contract.time_to_expiry,
                    quote.contract.option_type.value,
                    quote.expiry.isoformat(),
                    quote.bid,
                    quote.ask,
                    quote.volume,
                    quote.open_interest,
                ]
                for quote in chain.quotes
            ],
        }
    )


def _decode(payload: str) -> OptionsChain:
    data = json.loads(payload)
    return OptionsChain(
        ticker=data["ticker"],
        spot=data["spot"],
        dividend_yield=data["dividend_yield"],
        fetched_at=datetime.fromisoformat(data["fetched_at"]),
        quotes=tuple(
            OptionQuote(
                OptionContract(strike, years, OptionType(option_type)),
                date.fromisoformat(expiry),
                bid,
                ask,
                volume,
                open_interest,
            )
            for strike, years, option_type, expiry, bid, ask, volume, open_interest in data[
                "quotes"
            ]
        ),
    )
