"""Simple mainland A-share trading calendar utilities."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Optional

TRADING_SESSIONS = (
    (time(9, 30), time(11, 30)),  # Morning session
    (time(13, 0), time(15, 0)),   # Afternoon session
)


def _coerce_datetime(value: Optional[datetime | str]) -> datetime:
    if value is None:
        return datetime.now()
    if isinstance(value, datetime):
        return value
    value = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unsupported datetime format: {value}")


def is_trading_day(value: Optional[datetime | str] = None) -> bool:
    dt = _coerce_datetime(value)
    # Monday = 0, Sunday = 6
    return dt.weekday() < 5


def is_trading_hours(value: Optional[datetime | str] = None) -> bool:
    dt = _coerce_datetime(value)
    if not is_trading_day(dt):
        return False
    current_time = dt.time()
    for start, end in TRADING_SESSIONS:
        if start <= current_time <= end:
            return True
    return False


def get_previous_trading_day(value: Optional[datetime | str] = None) -> datetime:
    dt = _coerce_datetime(value)
    dt = dt.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    while not is_trading_day(dt):
        dt -= timedelta(days=1)
    return dt


def get_next_trading_day(value: Optional[datetime | str] = None) -> datetime:
    dt = _coerce_datetime(value)
    dt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    while not is_trading_day(dt):
        dt += timedelta(days=1)
    return dt


__all__ = [
    "TRADING_SESSIONS",
    "is_trading_day",
    "is_trading_hours",
    "get_previous_trading_day",
    "get_next_trading_day",
]
