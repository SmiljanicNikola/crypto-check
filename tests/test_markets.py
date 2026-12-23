from datetime import date, timedelta

import pytest

from playground.markets.dashboard import Section, build_section, remember
from playground.markets.insights import Prices, analyse
from playground.markets.sources import (
    CBOE_FILES,
    INDEXES,
    NoRedirects,
    checked_price,
    download,
    get_json,
    parse_candles,
    parse_index,
    parse_rates,
)

START = date(2026, 1, 1)


def daily(*prices: float) -> Prices:
    return [(START + timedelta(days=i), price) for i, price in enumerate(prices)]


def test_daily_change_and_direction():
    asset = analyse("BTC", "Bitcoin", daily(100, 110, 99))

    assert [day.change for day in asset.history] == [10.0, -10.0]
    assert asset.day_change == -10.0
    assert asset.best_day.date == date(2026, 1, 2)
    assert asset.worst_day.date == date(2026, 1, 3)
    assert asset.up_days == 1


def test_week_and_month_changes():
    asset = analyse("BTC", "Bitcoin", daily(*range(100, 140)))  # 100, 101 ... 139

    assert asset.week_change == pytest.approx((139 / 132 - 1) * 100, abs=0.01)
    assert asset.month_change == pytest.approx((139 / 109 - 1) * 100, abs=0.01)
    assert len(asset.history) == 30


def test_week_change_uses_friday_when_a_week_ago_was_a_weekend():
    friday, monday, next_sunday = date(2026, 1, 2), date(2026, 1, 5), date(2026, 1, 11)
    asset = analyse("EUR", "Euro", [(friday, 1.0), (monday, 5.0), (next_sunday, 1.1)])

    assert asset.week_change == 10.0
    assert asset.month_change is None


def test_rates_are_flipped_so_up_means_stronger():
    prices = parse_rates({"2026-01-02": {"EUR": 0.5}, "2026-01-01": {"EUR": 0.8}})

    assert prices["EUR"] == [(date(2026, 1, 1), 1.25), (date(2026, 1, 2), 2.0)]


def test_candles_are_sorted_and_old_days_dropped():
    candles = [[86400 * day, 1, 1, 1, day * 10, 1] for day in (3, 2, 1)]

    assert parse_candles(candles, since=date(1970, 1, 3)) == [
        (date(1970, 1, 3), 20.0),
        (date(1970, 1, 4), 30.0),
    ]


def test_one_failure_does_not_hide_the_rest():
    def get(symbol: str) -> Prices:
        if symbol == "BAD":
            raise TimeoutError
        return daily(1, 2)

    section = build_section("Test", "", "USD", {"OK": "Works", "BAD": "Broken"}, get)

    assert [asset.name for asset in section.assets] == ["Works"]
    assert section.failed == ["Broken"]


@pytest.mark.parametrize(
    "url",
    [
        "http://api.frankfurter.dev/v1/latest",  # not encrypted
        "https://example.com/prices",
        "https://cdn.cboe.com/",  # the old address, which redirects
        "https://api.frankfurter.dev.example.com/",
        "https://api.frankfurter.dev@example.com/",
        "file:///etc/passwd",
    ],
)
def test_only_allowed_websites_are_contacted(url):
    with pytest.raises(ValueError, match="Not an allowed website"):
        get_json(url)
    with pytest.raises(ValueError, match="Not an allowed website"):
        download(url)


@pytest.mark.parametrize(
    "value", [0, -1, float("nan"), float("inf"), "12", "<script>", None, True, [1]]
)
def test_strange_prices_are_rejected(value):
    with pytest.raises(ValueError, match="Not a price"):
        checked_price(value)


def moves(*changes: float) -> Prices:
    """Prices that change by the given percentages, one day after another."""
    prices = [100.0]
    for change in changes:
        prices.append(prices[-1] * (1 + change / 100))
    return daily(*prices)


def test_same_move_is_unusual_only_for_calm_assets():
    calm = analyse("EUR", "Euro", moves(*[0.2, -0.2] * 6, -1))
    wild = analyse("BTC", "Bitcoin", moves(*[3, -3] * 6, -1))

    assert (calm.times_normal, calm.unusual) == (5.0, True)
    assert (wild.times_normal, wild.unusual) == (0.3, False)


def test_one_wild_day_does_not_change_what_is_normal():
    asset = analyse("BTC", "Bitcoin", moves(*[1, -1] * 6, 40, 4))

    assert asset.normal_change == 1.0
    assert asset.unusual


@pytest.mark.parametrize("changes", [[1, -1, 9], [0] * 12 + [5]])
def test_nothing_is_marked_without_a_normal_day_to_compare(changes):
    asset = analyse("NEW", "New", moves(*changes))

    assert asset.times_normal is None
    assert not asset.unusual


def test_redirects_are_refused():
    assert NoRedirects().redirect_request(None, None, 307, "", {}, "https://example.com") is None


def test_index_file_is_read_and_old_days_dropped():
    text = "DATE,SPX\r\n12/17/2026,7196.6\r\n12/18/2026,7301.33\r\n12/21/2026,7349.16\r\n"

    assert parse_index(text, "SPX", since=date(2026, 12, 18)) == [
        (date(2026, 12, 18), 7301.33),
        (date(2026, 12, 21), 7349.16),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "<html>Blocked</html>",
        "DATE,VIX\n12/21/2026,17.0",  # a different index
        "DATE,SPX\n12/21/2026,nan",
        "DATE,SPX\n12/21/2026,-5",
        "DATE,SPX\n12/21/2026,<script>",
        "DATE,SPX\n12/21/2026,1,2",
        "DATE,SPX\nyesterday,7349.16",
    ],
)
def test_unexpected_index_files_are_rejected(text):
    with pytest.raises(ValueError):
        parse_index(text, "SPX", since=START)


def test_every_index_has_a_file():
    assert INDEXES.keys() == CBOE_FILES.keys()


def test_sections_are_remembered_unless_something_failed():
    results = [Section("", "", "", [], failed) for failed in (["Broken"], [], [])]
    calls = iter(results)
    get = remember(seconds=60)(lambda: next(calls))

    assert get() is results[0]
    assert get() is results[1]
    assert get() is results[1]
