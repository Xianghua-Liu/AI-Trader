"""Utility helpers and default stock universe for A-share trading."""

from __future__ import annotations

from typing import Iterable, List

# Core trading universe - representative large-cap constituents from CSI 300 and
# mainstream benchmarks.  Codes follow the conventional "code.EX" style used by
# most broker APIs.
A_SHARE_DEFAULT_SYMBOLS: List[str] = [
    "600519.SH",  # Kweichow Moutai
    "300750.SZ",  # CATL
    "601318.SH",  # Ping An Insurance
    "600036.SH",  # China Merchants Bank
    "000858.SZ",  # Wuliangye
    "002594.SZ",  # BYD
    "600276.SH",  # Jiangsu Hengrui Medicine
    "600900.SH",  # Yangtze Power
    "601888.SH",  # China Tourism Duty Free
    "000333.SZ",  # Midea Group
    "601166.SH",  # Industrial Bank
    "000002.SZ",  # Vanke A
    "600030.SH",  # CITIC Securities
    "601601.SH",  # China Pacific Insurance
    "000651.SZ",  # Gree Electric
    "000001.SZ",  # Ping An Bank
    "600031.SH",  # Sany Heavy Industry
    "600104.SH",  # SAIC Motor
    "601398.SH",  # ICBC
    "601939.SH",  # China Construction Bank
    "601857.SH",  # PetroChina
    "600028.SH",  # Sinopec
    "601288.SH",  # Agricultural Bank of China
    "601988.SH",  # Bank of China
    "601328.SH",  # Bank of Communications
    "601668.SH",  # China State Construction Engineering
    "601012.SH",  # LONGi Green Energy
    "002415.SZ",  # Hikvision
    "300760.SZ",  # Mindray Bio-Medical
    "002475.SZ",  # Luxshare Precision
    "600585.SH",  # Conch Cement
    "603288.SH",  # Haitian Flavouring & Food
    "600309.SH",  # Wanhua Chemical
    "002714.SZ",  # Muyuan Foods
    "600660.SH",  # Fuyao Glass
    "601633.SH",  # Great Wall Motor
    "600048.SH",  # Poly Developments
    "600196.SH",  # Fosun Pharma
    "601899.SH",  # Zijin Mining
    "600690.SH",  # Haier Smart Home
    "000768.SZ",  # AVIC Xi'an Aircraft
    "601336.SH",  # New China Life
    "600000.SH",  # Shanghai Pudong Development Bank
    "000725.SZ",  # BOE Technology
    "600703.SH",  # Sanan Optoelectronics
    "601225.SH",  # Shaanxi Coal and Chemical Industry
    "601390.SH",  # China Railway Group
    "600111.SH",  # China Northern Rare Earth
    "601006.SH",  # Daqin Railway
    "600837.SH",  # Haitong Securities
    "000538.SZ",  # Yunnan Baiyao
    "000100.SZ",  # TCL Technology
    "600745.SH",  # Wingtech Technology
    "601360.SH",  # Qihoo 360
    "600066.SH",  # Yutong Bus
]


def ensure_symbol_with_suffix(symbol: str) -> str:
    """Ensure a stock code is expressed in the canonical ``code.SEX`` format.*

    The helper infers the exchange suffix when missing and normalises casing.
    Supported mappings:
      - Codes beginning with 6/5/9/688 -> ``.SH`` (Shanghai, including STAR)
      - Codes beginning with 0/2/3 -> ``.SZ`` (Shenzhen, including ChiNext)
      - Codes beginning with 4/8 -> ``.BJ`` (Beijing Stock Exchange)

    Args:
        symbol: Stock identifier with or without exchange suffix.

    Returns:
        Normalised symbol string in upper case.
    """

    if symbol is None:
        raise ValueError("symbol cannot be None")

    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("symbol cannot be empty")

    if "." in symbol:
        code, exchange = symbol.split(".", 1)
        return f"{code.zfill(6)}.{exchange.upper()}"

    code = symbol.zfill(6)
    if code.startswith(("6", "5", "9")) or code.startswith("688"):
        exchange = "SH"
    elif code.startswith(("0", "2", "3")):
        exchange = "SZ"
    elif code.startswith(("4", "8")):
        exchange = "BJ"
    else:
        # Default to Shanghai if the prefix is unknown (rare)
        exchange = "SH"
    return f"{code}.{exchange}"


def symbol_to_stock_code(symbol: str) -> str:
    """Convert ``code.EX`` style symbols to pure numeric stock codes."""

    symbol = ensure_symbol_with_suffix(symbol)
    return symbol.split(".", 1)[0]


def stock_code_to_symbol(code: str) -> str:
    """Inverse helper returning canonical ``code.EX`` format for a raw code."""

    return ensure_symbol_with_suffix(code)


def is_a_share_symbol(symbol: str) -> bool:
    """Best-effort detection for whether a symbol belongs to mainland A shares."""

    try:
        normalized = ensure_symbol_with_suffix(symbol)
    except ValueError:
        return False
    return normalized.endswith((".SH", ".SZ", ".BJ"))


def expand_symbols(symbols: Iterable[str]) -> List[str]:
    """Normalise an iterable of symbols into canonical code strings."""

    return [ensure_symbol_with_suffix(sym) for sym in symbols]


DEFAULT_UNIVERSE: List[str] = A_SHARE_DEFAULT_SYMBOLS
__all__ = [
    "A_SHARE_DEFAULT_SYMBOLS",
    "DEFAULT_UNIVERSE",
    "ensure_symbol_with_suffix",
    "symbol_to_stock_code",
    "stock_code_to_symbol",
    "is_a_share_symbol",
    "expand_symbols",
]
