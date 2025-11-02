"""Download A-share daily price data via efinance and store locally."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, Optional
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.market_data import (
    A_SHARE_DEFAULT_SYMBOLS,
    ensure_symbol_with_suffix,
    get_market_data_client,
)

DATA_DIR = Path(__file__).resolve().parent
client = get_market_data_client()


def _coerce(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def build_daily_payload(symbol: str) -> Dict[str, Dict[str, Dict[str, Optional[float]]]]:
    records = client.get_quote_history(symbol, klt=101)
    if not records:
        return {}

    time_series: Dict[str, Dict[str, Optional[float]]] = {}
    last_refreshed: Optional[str] = None

    for record in records:
        date = record.get("date")
        if not date:
            continue
        bar = {
            "1. buy price": _coerce(record.get("open")),
            "2. high": _coerce(record.get("high")),
            "3. low": _coerce(record.get("low")),
            "4. sell price": _coerce(record.get("close")),
            "5. volume": _coerce(record.get("volume")),
        }
        time_series[date] = bar
        if last_refreshed is None or date > last_refreshed:
            last_refreshed = date

    meta = {
        "1. Information": "Daily Prices (buy price, high, low, sell price) and Volumes - efinance",
        "2. Symbol": ensure_symbol_with_suffix(symbol),
        "3. Last Refreshed": last_refreshed,
        "4. Output Format": "JSON",
        "5. Time Zone": "Asia/Shanghai",
        "6. Data Source": "efinance",
        "7. Downloaded At": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    # Sort by date ascending for readability
    ordered_series = dict(sorted(time_series.items()))
    return {"Meta Data": meta, "Time Series (Daily)": ordered_series}


def save_daily(symbol: str) -> None:
    payload = build_daily_payload(symbol)
    if not payload:
        print(f"⚠️  No data retrieved for {symbol}")
        return

    filename = f"daily_prices_{ensure_symbol_with_suffix(symbol)}.json"
    file_path = DATA_DIR / filename
    with file_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=4)
    print(f"✅ Saved {symbol} daily prices to {file_path}")


def download_symbols(symbols: Iterable[str]) -> None:
    for symbol in symbols:
        try:
            save_daily(symbol)
        except Exception as exc:  # pragma: no cover - network dependent
            print(f"❌ Failed to download {symbol}: {exc}")


if __name__ == "__main__":
    download_symbols(A_SHARE_DEFAULT_SYMBOLS)
