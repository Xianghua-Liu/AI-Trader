"""Market data utilities for the mainland A-share deployment."""

from .symbols import (
    A_SHARE_DEFAULT_SYMBOLS,
    DEFAULT_UNIVERSE,
    ensure_symbol_with_suffix,
    expand_symbols,
    is_a_share_symbol,
    stock_code_to_symbol,
    symbol_to_stock_code,
)
from .calendar import (
    TRADING_SESSIONS,
    get_next_trading_day,
    get_previous_trading_day,
    is_trading_day,
    is_trading_hours,
)
from .efinance_client import EfinanceDataClient, get_market_data_client

__all__ = [
    "A_SHARE_DEFAULT_SYMBOLS",
    "DEFAULT_UNIVERSE",
    "ensure_symbol_with_suffix",
    "expand_symbols",
    "is_a_share_symbol",
    "stock_code_to_symbol",
    "symbol_to_stock_code",
    "TRADING_SESSIONS",
    "get_next_trading_day",
    "get_previous_trading_day",
    "is_trading_day",
    "is_trading_hours",
    "EfinanceDataClient",
    "get_market_data_client",
]
