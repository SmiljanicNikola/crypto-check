"""Turn a list of daily prices into "how much did it change, and which way?"."""

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median

type Prices = list[tuple[date, float]]  # one entry per day, oldest first

# A move this many times the normal size counts as unusual. Lower it to flag more days.
UNUSUAL_TIMES = 3
MIN_DAYS_FOR_NORMAL = 10


@dataclass
class Day:
    date: date
    price: float
    change: float  # percent, compared with the day before


@dataclass
class Asset:
    symbol: str
    name: str
    price: float
    day_change: float
    week_change: float | None
    month_change: float | None
    history: list[Day]  # the last 30 days, oldest first
    best_day: Day
    worst_day: Day
    up_days: int
    normal_change: float | None  # the size of a typical day, ignoring direction
    times_normal: float | None  # how big the latest day was compared with that
    unusual: bool


def percent_change(old: float, new: float) -> float:
    return round((new / old - 1) * 100, 2)


def change_since(prices: Prices, days_ago: int) -> float | None:
    """Percent change over a period, or None if the prices don't go back that far."""
    latest_day, latest_price = prices[-1]
    start = latest_day - timedelta(days=days_ago)
    # Currencies have no weekend prices, so use the closest earlier day.
    earlier = [price for day, price in prices if day <= start]
    return percent_change(earlier[-1], latest_price) if earlier else None


def normal_change(earlier_days: list[Day]) -> float | None:
    """The typical size of a daily change, or None if there is too little to go on.

    Uses the median, so one wild day doesn't make every other day look calm.
    """
    if len(earlier_days) < MIN_DAYS_FOR_NORMAL:
        return None
    return round(median(abs(day.change) for day in earlier_days), 2) or None


def analyse(symbol: str, name: str, prices: Prices) -> Asset:
    if len(prices) < 2:
        raise ValueError(f"Not enough prices for {name}")

    days = [
        Day(day, price, percent_change(previous, price))
        for (_, previous), (day, price) in zip(prices, prices[1:], strict=False)
    ]
    month_ago = days[-1].date - timedelta(days=30)
    history = [day for day in days if day.date > month_ago]
    normal = normal_change(history[:-1])
    times_normal = round(abs(days[-1].change) / normal, 1) if normal else None

    return Asset(
        symbol=symbol,
        name=name,
        price=days[-1].price,
        day_change=days[-1].change,
        week_change=change_since(prices, 7),
        month_change=change_since(prices, 30),
        history=history,
        best_day=max(history, key=lambda day: day.change),
        worst_day=min(history, key=lambda day: day.change),
        up_days=sum(day.change > 0 for day in history),
        normal_change=normal,
        times_normal=times_normal,
        unusual=times_normal is not None and times_normal >= UNUSUAL_TIMES,
    )
