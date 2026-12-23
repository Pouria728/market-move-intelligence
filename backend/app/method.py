"""The live facts behind the "How we measure" page.

Everything the page states as a number comes from here, read from the same
constants and data the measurements use - so the explanation can't drift
from what the code actually does (a threshold re-measured, a new benchmark,
more history) the way hand-written text would.
"""

import datetime
import threading
import time
from typing import Optional

from . import db, extended_hours, impact, noise

ASSET_NAMES = {"BTC": "Bitcoin", "NVDA": "NVIDIA"}
PEER_NAMES = {
    "ETH": "Ethereum",
    "QQQ": "the 100 biggest Nasdaq companies (QQQ)",
    "SOX": "the chip-stock index (SOX)",
    "SMH": "the chip-stock fund (SMH)",
}
CACHE_SECONDS = 300
_cache: dict = {}
_lock = threading.Lock()


def _first_time(sql: str, params: tuple) -> Optional[str]:
    rows = db.fetch_all_raw(sql, params)
    value = rows[0]["t"] if rows else None
    return value.isoformat() if isinstance(value, datetime.datetime) else None


def _calmest(symbol: str) -> Optional[float]:
    """The lowest the day bar has been since history allows one - to show
    readers how much it moves between calm and turbulent spells."""
    model = noise.model_for(symbol, impact.SECTOR_BENCHMARK[symbol], symbol in impact.SESSION_TRADED_ASSETS)
    bars = []
    day = datetime.datetime(2026, 6, 1)
    while day < datetime.datetime.now():
        bar = model.bar(24, day)
        if bar is not None:
            bars.append(bar)
        day += datetime.timedelta(days=1)
    return round(min(bars), 3) if bars else None


def _asset_facts(symbol: str) -> dict:
    record = impact.compute_track_record(symbol)
    peers = impact.SECTOR_BENCHMARK.get(symbol, [])
    peer_since = [
        _first_time("SELECT MIN(Record_Time) AS t FROM dbo.Macro_Indicators WHERE Indicator_Symbol = ?", (p,))
        for p in peers
    ]
    return {
        "Symbol": symbol,
        "Name": ASSET_NAMES.get(symbol, symbol),
        "Peers": [PEER_NAMES.get(p, p) for p in peers],
        "Peers_Outside_Session": (
            PEER_NAMES[extended_hours.BENCHMARK_SYMBOL] if symbol in impact.SESSION_TRADED_ASSETS else None
        ),
        "Session_Traded": symbol in impact.SESSION_TRADED_ASSETS,
        "Threshold_1h_Percent": impact._move_threshold(symbol, 1, datetime.datetime.now()),
        "Threshold_24h_Percent": impact._move_threshold(symbol, 24, datetime.datetime.now()),
        "Calm_Threshold_24h_Percent": _calmest(symbol),
        "Prices_Since": _first_time(
            "SELECT MIN(Record_Time) AS t FROM dbo.Market_Prices WHERE Asset_Symbol = ?", (symbol,)
        ),
        "News_Since": _first_time(
            "SELECT MIN(COALESCE(Published_Time, Record_Time)) AS t FROM dbo.Market_Signals WHERE Asset_Symbol = ?",
            (symbol,),
        ),
        "Peers_Since": min((t for t in peer_since if t), default=None),
        "Headlines": record["Total_Signals"],
        "Price_Moves": record["Market_Moves"],
        "Clear_Moves": record["Decisive_Moves"],
        "Right": record["Confirmed"],
        "Wrong": record["Against_Call"],
        "Inconclusive": record["Inconclusive"],
        "Accuracy_Percent": record["Directional_Accuracy_Percent"],
        "Confidence_Gap_Percent": record["Calibration_Error_Percent"],
        "Baseline": record["Baseline"],
    }


def build_method() -> dict:
    with _lock:
        cached = _cache.get("method")
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
        result = {
            "Significance_Z": impact.SIGNIFICANCE_Z,
            "Same_Move_Window_Minutes": int(impact.MARKET_MOVE_SPAN.total_seconds() // 60),
            "Max_Price_Gap_Minutes": int(impact.MAX_PRICE_GAP.total_seconds() // 60),
            "Assets": [_asset_facts(symbol) for symbol in ("BTC", "NVDA")],
        }
        _cache["method"] = (time.monotonic(), result)
        return result
