"""This week's move, split into layers: how much the whole stock market moved,
how much more (or less) the asset's own group moved, and how much more the
asset itself moved on top of that.

    NVDA: whole market (S&P 500) -> chip stocks (SOX) beyond the market
          -> Nvidia's own move beyond chip stocks
    BTC:  whole market (S&P 500) -> crypto (Ether) beyond the market
          -> Bitcoin's own move beyond Ether

The layers add up to the asset's move (simple subtraction, in percentage
points). This says how much an asset moved WITH its groups and how much on
its own - not what caused it.

The window is the last 7 days, up to the latest price we have for the asset;
every series uses its last price at or before each end (the stock market is
closed at weekends, so its "now" is the last close).
"""

import bisect
import datetime
import threading
from typing import Optional

from . import db

WINDOW = datetime.timedelta(days=7)
MAX_STALE = datetime.timedelta(days=4)   # a long weekend, not more
CACHE_FOR = datetime.timedelta(minutes=5)

LAYERS = {
    "NVDA": [("market", "SP500", "the whole US stock market (S&P 500)"),
             ("group", "SOX", "chip stocks (SOX index)")],
    "BTC": [("market", "SP500", "the whole US stock market (S&P 500)"),
            ("group", "ETH", "crypto (Ether)")],
}
OWN_NAME = {"NVDA": "Nvidia", "BTC": "Bitcoin"}

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


def _series(sql: str, params: tuple) -> tuple[list, list]:
    rows = db.fetch_all_raw(sql, params)
    return [r["T"] for r in rows], [float(r["V"]) for r in rows]


def price_at(times: list, values: list, moment: datetime.datetime) -> Optional[float]:
    i = bisect.bisect_right(times, moment) - 1
    if i < 0 or moment - times[i] > MAX_STALE:
        return None
    return values[i]


def change(times, values, start, end) -> Optional[float]:
    before, after = price_at(times, values, start), price_at(times, values, end)
    if before is None or after is None or before == 0:
        return None
    return (after - before) / before * 100


def split(own: float, group: Optional[float], market: Optional[float]) -> Optional[dict]:
    """Percentage-point layers that add up to `own`."""
    if group is None or market is None:
        return None
    return {
        "market": round(market, 2),
        "group": round(group - market, 2),
        "own": round(own - group, 2),
    }


def main_driver(layers: dict) -> str:
    """The layer with the largest size, or 'mixed' when none clearly leads
    (the largest is less than half of all movement)."""
    sizes = {k: abs(v) for k, v in layers.items()}
    total = sum(sizes.values())
    if total == 0:
        return "mixed"
    top = max(sizes, key=sizes.get)
    return top if sizes[top] / total >= 0.5 else "mixed"


def _compute(symbol: str) -> dict:
    since = datetime.datetime.now() - WINDOW - datetime.timedelta(days=MAX_STALE.days + 1)
    own_t, own_v = _series(
        "SELECT Record_Time AS T, Price AS V FROM dbo.Market_Prices WHERE Asset_Symbol = ? AND Record_Time >= ? ORDER BY Record_Time",
        (symbol, since),
    )
    if not own_t:
        return {"symbol": symbol, "available": False}
    end = own_t[-1]
    start = end - WINDOW
    own = change(own_t, own_v, start, end)

    moves = {}
    for key, ticker, _ in LAYERS[symbol]:
        t, v = _series(
            "SELECT Record_Time AS T, Value AS V FROM dbo.Macro_Indicators WHERE Indicator_Symbol = ? AND Record_Time >= ? ORDER BY Record_Time",
            (ticker, since),
        )
        moves[key] = change(t, v, start, end) if t else None

    layers = split(own, moves.get("group"), moves.get("market")) if own is not None else None
    return {
        "symbol": symbol,
        "available": layers is not None,
        "start": start.astimezone().isoformat(),
        "end": end.astimezone().isoformat(),
        "ownName": OWN_NAME[symbol],
        "ownPercent": None if own is None else round(own, 2),
        "groupPercent": None if moves.get("group") is None else round(moves["group"], 2),
        "marketPercent": None if moves.get("market") is None else round(moves["market"], 2),
        "names": {key: name for key, _, name in LAYERS[symbol]},
        "layers": layers,
        "mainDriver": main_driver(layers) if layers else None,
    }


def build_week_breakdown(symbol: str) -> dict:
    now = datetime.datetime.now()
    with _lock:
        hit = _cache.get(symbol)
        if hit and now - hit[0] < CACHE_FOR:
            return hit[1]
    data = _compute(symbol)
    with _lock:
        _cache[symbol] = (now, data)
    return data
