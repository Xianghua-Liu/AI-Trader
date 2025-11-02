"""Thin wrapper around efinance with caching and schema normalisation."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd

try:
    import efinance as ef  # type: ignore
except ImportError as exc:  # pragma: no cover - dependency injected via requirements
    raise ImportError(
        "efinance must be installed (pip install efinance)."
    ) from exc

from .symbols import ensure_symbol_with_suffix, symbol_to_stock_code


def _to_numeric(value: Any) -> Optional[float]:
    try:
        if value in ("", None, "--"):
            return None
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


class EfinanceDataClient:
    """Shared singleton client that manages caching of efinance responses."""

    _instance: "EfinanceDataClient" | None = None
    _instance_lock = threading.Lock()

    def __init__(
        self,
        realtime_ttl: int = 5,
        daily_ttl: int = 600,
        intraday_ttl: int = 120,
    ) -> None:
        self._realtime_ttl = timedelta(seconds=realtime_ttl)
        self._daily_ttl = timedelta(seconds=daily_ttl)
        self._intraday_ttl = timedelta(seconds=intraday_ttl)

        self._realtime_cache: Dict[Tuple[str, ...], Dict[str, Any]] = {}
        self._daily_cache: Dict[Tuple[str, int, str, str, int], Dict[str, Any]] = {}
        self._intraday_cache: Dict[Tuple[str, int, str, str, int], Dict[str, Any]] = {}
        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # Singleton helpers
    # ------------------------------------------------------------------
    @classmethod
    def get_instance(cls) -> "EfinanceDataClient":
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # ------------------------------------------------------------------
    # Realtime quotes
    # ------------------------------------------------------------------
    def get_realtime_quotes(self, symbols: Iterable[str]) -> Dict[str, Dict[str, Any]]:
        normalised = [ensure_symbol_with_suffix(sym) for sym in symbols]
        if not normalised:
            return {}
        stock_codes = {sym: symbol_to_stock_code(sym) for sym in normalised}
        cache_key = tuple(sorted(normalised))
        now = datetime.now()

        with self._lock:
            cached = self._realtime_cache.get(cache_key)
            if cached and now - cached["timestamp"] < self._realtime_ttl:
                return cached["data"]

        try:
            df = ef.stock.get_realtime_quotes(stock_codes=list(stock_codes.values()))
        except Exception as exc:  # pragma: no cover - network dependent
            data: Dict[str, Dict[str, Any]] = {}
            with self._lock:
                self._realtime_cache[cache_key] = {"timestamp": now, "data": data, "error": exc}
            return data

        if df is None or df.empty:
            data = {}
        else:
            if "股票代码" not in df.columns and "证券代码" in df.columns:
                df = df.rename(columns={"证券代码": "股票代码"})
            rename_map = {
                "最新价": "latest",
                "今开": "open",
                "最高": "high",
                "最低": "low",
                "成交量": "volume",
                "成交额": "amount",
                "涨跌幅": "change_percent",
                "涨跌额": "change",
                "昨收": "prev_close",
            }
            df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

            data = {}
            for _, row in df.iterrows():
                code = str(row.get("股票代码", "")).zfill(6)
                symbol = ensure_symbol_with_suffix(code)
                entry = {
                    "symbol": symbol,
                    "code": code,
                    "latest": _to_numeric(row.get("latest")),
                    "open": _to_numeric(row.get("open")),
                    "high": _to_numeric(row.get("high")),
                    "low": _to_numeric(row.get("low")),
                    "volume": _to_numeric(row.get("volume")),
                    "amount": _to_numeric(row.get("amount")),
                    "change_percent": _to_numeric(row.get("change_percent")),
                    "change": _to_numeric(row.get("change")),
                    "prev_close": _to_numeric(row.get("prev_close")),
                    "timestamp": now.isoformat(timespec="seconds"),
                }
                data[symbol] = entry

        with self._lock:
            self._realtime_cache[cache_key] = {"timestamp": now, "data": data}
        return data

    def get_realtime_quote(self, symbol: str) -> Optional[Dict[str, Any]]:
        quotes = self.get_realtime_quotes([symbol])
        symbol = ensure_symbol_with_suffix(symbol)
        return quotes.get(symbol)

    # ------------------------------------------------------------------
    # Historical quotes
    # ------------------------------------------------------------------
    def get_quote_history(
        self,
        symbol: str,
        *,
        beg: Optional[str] = None,
        end: Optional[str] = None,
        klt: int = 101,
        fqt: int = 1,
    ) -> List[Dict[str, Any]]:
        symbol = ensure_symbol_with_suffix(symbol)
        code = symbol_to_stock_code(symbol)
        now = datetime.now()
        if beg is None:
            if klt == 101:
                beg_dt = now - timedelta(days=365)
            else:
                beg_dt = now - timedelta(days=30)
            beg = beg_dt.strftime("%Y%m%d")
        if end is None:
            end = now.strftime("%Y%m%d")

        cache_key = (symbol, klt, beg, end, fqt)
        cache_store = self._daily_cache if klt >= 101 else self._intraday_cache
        ttl = self._daily_ttl if klt >= 101 else self._intraday_ttl
        with self._lock:
            cached = cache_store.get(cache_key)
            if cached and now - cached["timestamp"] < ttl:
                return cached["data"]

        try:
            df = ef.stock.get_quote_history(
                stock_codes=code,
                beg=beg,
                end=end,
                klt=klt,
                fqt=fqt,
                use_id_cache=True,
            )
        except Exception as exc:  # pragma: no cover - network dependent
            with self._lock:
                cache_store[cache_key] = {"timestamp": now, "data": [], "error": exc}
            return []

        if isinstance(df, dict):
            # When multiple codes are requested, efinance returns dict.
            df = df.get(code)
        if df is None or len(df) == 0:
            records: List[Dict[str, Any]] = []
        else:
            rename_map = {
                "日期": "date",
                "时间": "time",
                "开盘": "open",
                "收盘": "close",
                "最高": "high",
                "最低": "low",
                "成交量": "volume",
                "成交额": "amount",
                "涨跌幅": "change_percent",
                "涨跌额": "change",
                "昨收": "prev_close",
            }
            df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
            if "date" not in df.columns and "time" in df.columns:
                df["date"] = df["time"]
            if "time" not in df.columns and "date" in df.columns:
                df["time"] = df["date"]

            # Normalise timestamp strings to second precision
            if "time" in df.columns:
                df["time"] = pd.to_datetime(df["time"], errors="coerce")
                df["time"] = df["time"].dt.strftime("%Y-%m-%d %H:%M:%S")
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")

            numeric_cols = [
                "open",
                "close",
                "high",
                "low",
                "volume",
                "amount",
                "change",
                "change_percent",
                "prev_close",
            ]
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")

            records = df.to_dict(orient="records")
            for record in records:
                record["symbol"] = symbol
                record["code"] = code

        with self._lock:
            cache_store[cache_key] = {"timestamp": now, "data": records}
        return records

    def get_daily_bar(self, symbol: str, date: str) -> Optional[Dict[str, Any]]:
        date = datetime.strptime(date, "%Y-%m-%d").strftime("%Y-%m-%d")
        history = self.get_quote_history(symbol, beg=date.replace("-", ""), end=date.replace("-", ""))
        for record in history:
            if record.get("date") == date:
                return record
        return None

    def get_minute_bar(self, symbol: str, timestamp: str) -> Optional[Dict[str, Any]]:
        target = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
        beg = (target - timedelta(days=7)).strftime("%Y%m%d")
        end = (target + timedelta(days=1)).strftime("%Y%m%d")
        history = self.get_quote_history(symbol, beg=beg, end=end, klt=1)
        target_str = target.strftime("%Y-%m-%d %H:%M:%S")
        for record in history:
            time_str = record.get("time")
            if time_str == target_str:
                return record
            if time_str and time_str.startswith(target_str[:-2]):  # fallback when seconds missing
                return record
        return None

    def clear_cache(self) -> None:
        with self._lock:
            self._realtime_cache.clear()
            self._daily_cache.clear()
            self._intraday_cache.clear()


def get_market_data_client() -> EfinanceDataClient:
    return EfinanceDataClient.get_instance()


__all__ = [
    "EfinanceDataClient",
    "get_market_data_client",
]
