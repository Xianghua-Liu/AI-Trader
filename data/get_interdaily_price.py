"""Download A-share intraday (60min) price data via efinance."""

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


def build_intraday_payload(symbol: str) -> Dict[str, Dict[str, Dict[str, Optional[float]]]]:
    records = client.get_quote_history(symbol, klt=60)
    if not records:
        return {}

    series: Dict[str, Dict[str, Optional[float]]] = {}
    last_refreshed: Optional[str] = None

    for record in records:
        timestamp = record.get("time")
        if not timestamp:
            continue
        bar = {
            "1. buy price": _coerce(record.get("open")),
            "2. high": _coerce(record.get("high")),
            "3. low": _coerce(record.get("low")),
            "4. sell price": _coerce(record.get("close")),
            "5. volume": _coerce(record.get("volume")),
        }
        series[timestamp] = bar
        if last_refreshed is None or timestamp > last_refreshed:
            last_refreshed = timestamp

    meta = {
        "1. Information": "Intraday (60min) prices - efinance",
        "2. Symbol": ensure_symbol_with_suffix(symbol),
        "3. Last Refreshed": last_refreshed,
        "4. Interval": "60min",
        "5. Time Zone": "Asia/Shanghai",
        "6. Data Source": "efinance",
        "7. Downloaded At": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    ordered_series = dict(sorted(series.items()))
    return {"Meta Data": meta, "Time Series (60min)": ordered_series}


def update_intraday(symbol: str) -> None:
    payload = build_intraday_payload(symbol)
    if not payload:
        print(f"⚠️  No intraday data retrieved for {symbol}")
        return

    filename = f"daily_prices_{ensure_symbol_with_suffix(symbol)}.json"
    file_path = DATA_DIR / filename

    if file_path.exists():
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"Meta Data": payload.get("Meta Data", {})}

    data["Time Series (60min)"] = payload.get("Time Series (60min)", {})
    # Ensure Meta Data contains latest refresh information for intraday
    data.setdefault("Meta Data", {}).update({
        "2. Symbol": ensure_symbol_with_suffix(symbol),
        "Last Intraday Update": payload["Meta Data"].get("3. Last Refreshed"),
        "Intraday Interval": "60min",
    })

    with file_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    print(f"✅ Updated intraday data for {symbol} -> {file_path}")


def download_symbols(symbols: Iterable[str]) -> None:
    for symbol in symbols:
        try:
            update_intraday(symbol)
        except Exception as exc:  # pragma: no cover - network dependent
            print(f"❌ Failed to update intraday data for {symbol}: {exc}")


if __name__ == "__main__":
    download_symbols(A_SHARE_DEFAULT_SYMBOLS)
