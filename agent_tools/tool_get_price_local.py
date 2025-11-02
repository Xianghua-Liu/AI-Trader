from pathlib import Path
import json
from datetime import datetime
from typing import Dict, Any, Optional
from fastmcp import FastMCP
import os
import sys
from dotenv import load_dotenv
load_dotenv()

mcp = FastMCP("LocalPrices")

# Ensure project root is on sys.path for absolute imports like `tools.*`
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from tools.general_tools import get_config_value
from tools.market_data.symbols import ensure_symbol_with_suffix
from tools.market_data.efinance_client import get_market_data_client

market_client = get_market_data_client()


def _sanitize_float(value) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _build_market_response(symbol: str, timestamp: str, source: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    open_price = _sanitize_float(source.get("open"))
    high_price = _sanitize_float(source.get("high"))
    low_price = _sanitize_float(source.get("low"))
    close_candidate = source.get("close")
    if close_candidate is None:
        close_candidate = source.get("4. sell price")
    if close_candidate is None:
        close_candidate = source.get("sell_price")
    if close_candidate is None:
        close_candidate = source.get("latest")
    close_price = _sanitize_float(close_candidate)
    volume = _sanitize_float(source.get("volume"))
    amount = _sanitize_float(source.get("amount"))

    if open_price is None and close_price is None:
        return None

    ohlcv: Dict[str, Optional[float]] = {
        "open": open_price,
        "high": high_price,
        "low": low_price,
        "close": close_price,
        "volume": volume,
    }
    if amount is not None:
        ohlcv["amount"] = amount

    return {
        "symbol": symbol,
        "date": timestamp,
        "ohlcv": ohlcv,
    }


def _workspace_data_path(filename: str) -> Path:
    base_dir = Path(__file__).resolve().parents[1]
    return base_dir / "data" / filename


def _validate_date_daily(date_str: str) -> None:
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("date must be in YYYY-MM-DD format") from exc

def _validate_date_hourly(date_str: str) -> None:
    try:
        datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ValueError("date must be in YYYY-MM-DD HH:MM:SS format") from exc

@mcp.tool()
def get_price_local(symbol: str, date: str) -> Dict[str, Any]:
    """Read OHLCV data for specified stock and date. Get historical information for specified stock.
    
    Automatically detects date format and calls appropriate function:
    - Daily data: YYYY-MM-DD format (e.g., '2025-10-30')
    - Hourly data: YYYY-MM-DD HH:MM:SS format (e.g., '2025-10-30 14:30:00')

    Args:
        symbol: Stock symbol, e.g. 'IBM' or '600243.SHH'.
        date: Date in 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS' format. Based on your current time format.

    Returns:
        Dictionary containing symbol, date and ohlcv data.
    """
    # Detect date format
    result = None
    if ' ' in date or 'T' in date:
        # Contains time component, use hourly
        result =  get_price_local_hourly(symbol, date)
    else:
        # Date only, use daily
        result = get_price_local_daily(symbol, date)
    
    # log_file = get_config_value("LOG_FILE")
    # signature = get_config_value("SIGNATURE")
    
    # log_entry = {
    #     "signature": signature,
    #     "new_messages": [{"role": "tool:get_price_local", "content": result}]
    # }
    # with open(log_file, "a", encoding="utf-8") as f:
    #     f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    
    return result



def get_price_local_daily(symbol: str, date: str) -> Dict[str, Any]:
    """Read OHLCV data for specified stock and date. Get historical information for specified stock.

    Args:
        symbol: Stock symbol, e.g. 'IBM' or '600243.SHH'.
        date: Date in 'YYYY-MM-DD' format.

    Returns:
        Dictionary containing symbol, date and ohlcv data.
    """
    try:
        _validate_date_daily(date)
    except ValueError as e:
        return {"error": str(e), "symbol": symbol, "date": date}

    symbol = ensure_symbol_with_suffix(symbol)

    today_real = datetime.now().strftime("%Y-%m-%d")
    market_result: Optional[Dict[str, Any]] = None

    if date == today_real:
        quote = market_client.get_realtime_quote(symbol)
        if quote:
            market_result = _build_market_response(symbol, date, quote)

    if market_result is None:
        try:
            bar = market_client.get_daily_bar(symbol, date)
        except Exception:
            bar = None
        if bar:
            market_result = _build_market_response(symbol, date, bar)

    if market_result:
        return market_result

    filename = "merged.jsonl"
    data_path = _workspace_data_path(filename)
    if not data_path.exists():
        return {"error": f"Data file not found: {data_path}", "symbol": symbol, "date": date}

    with data_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            doc = json.loads(line)
            meta = doc.get("Meta Data", {})
            if meta.get("2. Symbol") != symbol:
                continue
            series = doc.get("Time Series (Daily)", {})
            day = series.get(date)
            if day is None:
                sample_dates = sorted(series.keys(), reverse=True)[:5]
                return {
                    "error": f"Data not found for date {date}. Please verify the date exists in data. Sample available dates: {sample_dates}",
                    "symbol": symbol,
                    "date": date
                }
            if date == get_config_value("TODAY_DATE"):
                return {
                    "symbol": symbol,
                    "date": date,
                    "ohlcv": {
                        "open": day.get("1. buy price"),
                        "high": "You can not get the current high price",
                        "low": "You can not get the current low price", 
                        "close": "You can not get the next close price",
                        "volume": "You can not get the current volume",
                    },
                }
            else:
                return {
                    "symbol": symbol,
                    "date": date,
                    "ohlcv": {
                        "open": day.get("1. buy price"),
                        "high": day.get("2. high"),
                        "low": day.get("3. low"), 
                        "close": day.get("4. sell price"),
                        "volume": day.get("5. volume"),
                    },
                }


    return {"error": f"No records found for stock {symbol} in local data", "symbol": symbol, "date": date}


def get_price_local_hourly(symbol: str, date: str) -> Dict[str, Any]:
    """Read OHLCV data for specified stock and date. Get historical information for specified stock.

    Args:
        symbol: Stock symbol, e.g. 'IBM' or '600243.SHH'.
        date: Date in 'YYYY-MM-DD' format.

    Returns:
        Dictionary containing symbol, date and ohlcv data.
    """
    try:
        _validate_date_hourly(date)
    except ValueError as e:
        return {"error": str(e), "symbol": symbol, "date": date}

    symbol = ensure_symbol_with_suffix(symbol)

    market_result: Optional[Dict[str, Any]] = None
    try:
        bar = market_client.get_minute_bar(symbol, date)
    except Exception:
        bar = None
    if bar:
        market_result = _build_market_response(symbol, date, bar)

    if market_result:
        return market_result

    filename = "merged.jsonl"
    data_path = _workspace_data_path(filename)
    if not data_path.exists():
        return {"error": f"Data file not found: {data_path}", "symbol": symbol, "date": date}

    with data_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            doc = json.loads(line)
            meta = doc.get("Meta Data", {})
            if meta.get("2. Symbol") != symbol:
                continue
            series = doc.get("Time Series (60min)", {})
            day = series.get(date)
            if day is None:
                sample_dates = sorted(series.keys(), reverse=True)[:5]
                return {
                    "error": f"Data not found for date {date}. Please verify the date exists in data. Sample available dates: {sample_dates}",
                    "symbol": symbol,
                    "date": date
                }
            if date == get_config_value("TODAY_DATE"):
                return {
                    "symbol": symbol,
                    "date": date,
                    "ohlcv": {
                        "open": day.get("1. buy price"),
                        "high": "You can not get the current high price",
                        "low": "You can not get the current low price", 
                        "close": "You can not get the next close price",
                        "volume": "You can not get the current volume",
                    },
                }
            else:
                return {
                    "symbol": symbol,
                    "date": date,
                    "ohlcv": {
                        "open": day.get("1. buy price"),
                        "high": day.get("2. high"),
                        "low": day.get("3. low"), 
                        "close": day.get("4. sell price"),
                        "volume": day.get("5. volume"),
                    },
                }

    return {"error": f"No records found for stock {symbol} in local data", "symbol": symbol, "date": date}


if __name__ == "__main__":
    
    port = int(os.getenv("GETPRICE_HTTP_PORT", "8003"))
    mcp.run(transport="streamable-http", port=port)

