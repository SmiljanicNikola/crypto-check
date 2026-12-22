"""Collect everything the page shows."""

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock

from playground.markets import sources
from playground.markets.insights import Asset, Prices, analyse

CACHE_SECONDS = 60


@dataclass
class Section:
    title: str
    note: str
    currency: str
    assets: list[Asset]
    failed: list[str]  # names we couldn't get prices for


@dataclass
class Dashboard:
    updated: datetime
    sections: list[Section]


def build_section(
    title: str, note: str, currency: str, names: dict[str, str], get: Callable[[str], Prices]
) -> Section:
    """Fetch and analyse each item. One failure doesn't stop the others."""

    def load(symbol: str) -> Asset | None:
        try:
            return analyse(symbol, names[symbol], get(symbol))
        except Exception as error:  # a website may send anything, so nothing may crash us
            print(f"Could not load {names[symbol]}: {error!r}")
            return None

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = dict(zip(names, pool.map(load, names), strict=True))

    return Section(
        title=title,
        note=note,
        currency=currency,
        assets=[asset for asset in results.values() if asset],
        failed=[names[symbol] for symbol, asset in results.items() if not asset],
    )


def crypto_section() -> Section:
    note = "Price of one coin. Days start at midnight UTC. Source: Coinbase."
    return build_section("Crypto", note, "USD", sources.COINS, sources.fetch_coin)


def currency_section() -> Section:
    base = sources.BASE_CURRENCY
    names = {code: name for code, name in sources.CURRENCIES.items() if code != base}
    try:
        prices = sources.fetch_currencies()
    except Exception as error:
        print(f"Could not load currencies: {error!r}")
        prices = {}
    note = (
        f"Value of one unit in {sources.CURRENCIES[base]}s. "
        "Set once per working day. Source: European Central Bank."
    )
    return build_section("Currencies", note, base, names, lambda code: prices[code])


_lock = Lock()
_cached: Dashboard | None = None
_cached_at = 0.0


def get_dashboard() -> Dashboard:
    """Return the dashboard, fetching new prices at most once a minute."""
    global _cached, _cached_at
    with _lock:
        if _cached is None or time.monotonic() - _cached_at > CACHE_SECONDS:
            dashboard = Dashboard(datetime.now(UTC), [crypto_section(), currency_section()])
            if any(section.failed for section in dashboard.sections):
                return dashboard  # incomplete, so try again next time
            _cached, _cached_at = dashboard, time.monotonic()
        return _cached
