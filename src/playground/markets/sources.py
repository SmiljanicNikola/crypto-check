"""Where the prices come from. All sources are free and need no account.

Nothing downloaded is ever run or saved to disk. Replies are read as plain data,
and every price must be a sensible number before it is used.
"""

import csv
import json
import math
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from playground.markets.insights import Prices

# Edit these lists to follow other things. Coins must be traded against USD on Coinbase.
COINS = {
    "BTC": "Bitcoin",
    "ETH": "Ethereum",
    "XRP": "XRP",
    "BNB": "BNB",
    "SOL": "Solana",
    "DOGE": "Dogecoin",
    "ADA": "Cardano",
    "LINK": "Chainlink",
    "AVAX": "Avalanche",
    "LTC": "Litecoin",
}
CURRENCIES = {
    "USD": "US dollar",
    "EUR": "Euro",
    "JPY": "Japanese yen",
    "GBP": "British pound",
    "CNY": "Chinese yuan",
    "CHF": "Swiss franc",
    "AUD": "Australian dollar",
    "CAD": "Canadian dollar",
    "HKD": "Hong Kong dollar",
    "SGD": "Singapore dollar",
    "NZD": "New Zealand dollar",
}
# Every other currency is measured against this one. Try "EUR".
BASE_CURRENCY = "USD"

# US stock indexes. Each one tracks the combined value of many companies.
INDEXES = {
    "SPX": "S&P 500",
    "DJI": "Dow Jones",
    "RUT": "Russell 2000",
}
# Cboe publishes the Dow Jones divided by 100, under the name DJX.
CBOE_FILES = {"SPX": ("SPX", 1), "DJI": ("DJX", 100), "RUT": ("RUT", 1)}

# A bit more than 30 days, so "30 days ago" exists even around holidays.
DAYS_TO_FETCH = 45

# The only websites this program may contact.
ALLOWED_HOSTS = {"api.exchange.coinbase.com", "api.frankfurter.dev", "cdn-api.cboe.com"}
MAX_BYTES = 1_000_000  # the largest real reply is about 300,000


class NoRedirects(HTTPRedirectHandler):
    """Refuse to be sent on to a different address."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def download(url: str) -> bytes:
    """Download data from an allowed website, over a verified encrypted connection."""
    address = urlsplit(url)
    if address.scheme != "https" or address.hostname not in ALLOWED_HOSTS:
        raise ValueError(f"Not an allowed website: {url}")
    request = Request(url, headers={"User-Agent": "python-market-dashboard/1.0"})
    with build_opener(NoRedirects).open(request, timeout=15) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError(f"Reply from {address.hostname} is suspiciously large")
    return body


def get_json(url: str) -> Any:
    return json.loads(download(url))


def checked_price(value: Any) -> float:
    """Accept only real, positive numbers."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"Not a price: {value!r}")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"Not a price: {value!r}")
    return float(value)


def first_day() -> date:
    return datetime.now(UTC).date() - timedelta(days=DAYS_TO_FETCH)


def fetch_coin(symbol: str) -> Prices:
    """Daily prices in US dollars. A crypto day runs from midnight to midnight UTC."""
    url = f"https://api.exchange.coinbase.com/products/{symbol}-USD/candles?granularity=86400"
    return parse_candles(get_json(url), since=first_day())


def parse_candles(candles: list[list[float]], since: date) -> Prices:
    # Each candle is [time, low, high, open, close, volume], newest first.
    prices = [(datetime.fromtimestamp(c[0], UTC).date(), checked_price(c[4])) for c in candles]
    return sorted(entry for entry in prices if entry[0] >= since)


def fetch_currencies() -> dict[str, Prices]:
    """Daily European Central Bank rates, published on working days only."""
    symbols = ",".join(code for code in CURRENCIES if code != BASE_CURRENCY)
    url = f"https://api.frankfurter.dev/v1/{first_day()}..?base={BASE_CURRENCY}&symbols={symbols}"
    return parse_rates(get_json(url)["rates"])


def parse_rates(rates: dict[str, dict[str, float]]) -> dict[str, Prices]:
    prices: dict[str, Prices] = {}
    for day, values in sorted(rates.items()):
        for code, per_base in values.items():
            # The source says "1 USD = 0.92 EUR". Flip it to "1 EUR = 1.09 USD",
            # so that a rising number means that currency got stronger.
            prices.setdefault(code, []).append(
                (date.fromisoformat(day), 1 / checked_price(per_base))
            )
    return prices


def fetch_index(symbol: str) -> Prices:
    """Closing values from Cboe, the exchange group. Published after each US trading day."""
    name, multiplier = CBOE_FILES[symbol]
    url = f"https://cdn-api.cboe.com/api/global/us_indices/daily_prices/{name}_History.csv"
    prices = parse_index(download(url).decode("ascii"), name, since=first_day())
    return [(day, value * multiplier) for day, value in prices]


def parse_index(text: str, name: str, since: date) -> Prices:
    header, *rows = csv.reader(text.splitlines())
    if header != ["DATE", name]:
        raise ValueError(f"Not the {name} file: {header!r}")
    prices = [
        (datetime.strptime(day, "%m/%d/%Y").date(), checked_price(float(value)))
        for day, value in rows
    ]
    return sorted(entry for entry in prices if entry[0] >= since)
