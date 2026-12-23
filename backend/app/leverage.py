"""Borrowed bets on Bitcoin - often the reason for a move that no headline
explains.

Many Bitcoin traders bet with borrowed money on "perpetual futures". Three
public numbers from Binance, the largest of those markets (free, no key):

  open positions   how many Bitcoin are tied up in open bets (open interest).
                   A big drop with a falling price means bets were closed in
                   a hurry - often forced - which pushes the price further.
  funding fee      paid every 8 hours between the two sides. Positive: those
                   betting on a rise pay, i.e. that side is crowded.
  long share       of Binance accounts with a futures bet, how many bet on a
                   rise.

Each is set against its own usual level over the past weeks, the same way
the rest of the site compares with "normal" rather than a fixed number.
"""

import datetime
import json
import statistics
import threading
import time
import urllib.parse
import urllib.request
from typing import Optional

BASE = "https://fapi.binance.com"
SYMBOL = "BTCUSDT"
CACHE_SECONDS = 600
# A 24-hour drop in open positions bigger than 95% of the past month's 24-hour
# changes, together with a falling price = a rush of closed bets.
FLUSH_PERCENTILE = 0.95
# Binance's standard funding fee (percent per 8 hours) when neither side is crowded.
STANDARD_FEE = 0.01

_cache: dict = {}
_lock = threading.Lock()


def _get(path: str, params: dict):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read())


def _percentile(values: list[float], share: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def summarize(open_interest: list[dict], funding: list[dict], long_short: list[dict]) -> dict:
    """The readings and how each compares with its own usual level.
    open_interest: hourly [{timestamp, sumOpenInterest}] (oldest first),
    funding: [{fundingTime, fundingRate}], long_short: hourly [{timestamp, longAccount}]."""
    out: dict = {}

    oi = [(int(r["timestamp"]), float(r["sumOpenInterest"])) for r in open_interest]
    oi.sort()
    if len(oi) >= 48:
        now_oi = oi[-1][1]
        day_ago = oi[-25][1]
        change = (now_oi - day_ago) / day_ago * 100
        # Every 24-hour change in the history, excluding the current one.
        past = [(oi[i][1] - oi[i - 24][1]) / oi[i - 24][1] * 100 for i in range(24, len(oi) - 1)]
        usual = statistics.median(abs(c) for c in past) if past else None
        big_drop = _percentile([-c for c in past], FLUSH_PERCENTILE)
        out["openInterest"] = {
            "bitcoin": round(now_oi),
            "change24hPercent": round(change, 1),
            "usualChangePercent": round(usual, 1) if usual is not None else None,
            "level": (
                None if usual is None
                else "much_more" if abs(change) >= 3 * usual
                else "more" if abs(change) >= 1.5 * usual
                else "usual"
            ),
            "bigDrop": big_drop is not None and -change >= big_drop and change < 0,
            "days": round((oi[-1][0] - oi[0][0]) / 86_400_000),
        }

    rates = [(int(r["fundingTime"]), float(r["fundingRate"]) * 100) for r in funding]
    rates.sort()
    if rates:
        latest = rates[-1][1]
        history = [r for _, r in rates[:-1]]
        high = _percentile(history, 0.9)
        low = _percentile(history, 0.1)
        out["funding"] = {
            "percentPer8h": round(latest, 4),
            "usualPercentPer8h": round(statistics.median(history), 4) if history else None,
            # 0.01% per 8 hours is Binance's standard fee for a balanced
            # market (the most common value), so only above it - and above
            # 9 in 10 past readings - is that side crowded.
            "level": (
                None if high is None
                else "risers_paying_a_lot" if latest > max(high, STANDARD_FEE)
                else "fallers_paying" if latest < 0
                else "low" if latest < STANDARD_FEE and latest <= low
                else "usual"
            ),
            "days": round((rates[-1][0] - rates[0][0]) / 86_400_000),
        }

    shares = [(int(r["timestamp"]), float(r["longAccount"]) * 100) for r in long_short]
    shares.sort()
    if shares:
        latest = shares[-1][1]
        usual = statistics.median(s for _, s in shares[:-1]) if len(shares) > 1 else None
        out["longShare"] = {
            "percent": round(latest),
            "usualPercent": round(usual) if usual is not None else None,
            "days": round((shares[-1][0] - shares[0][0]) / 86_400_000),
        }
    return out


def _compute() -> Optional[dict]:
    try:
        oi = _get("/futures/data/openInterestHist", {"symbol": SYMBOL, "period": "1h", "limit": 500})
        funding = _get("/fapi/v1/fundingRate", {"symbol": SYMBOL, "limit": 270})   # ~90 days
        long_short = _get("/futures/data/globalLongShortAccountRatio", {"symbol": SYMBOL, "period": "1h", "limit": 500})
    except (OSError, ValueError):
        return None
    data = summarize(oi, funding, long_short)
    data["source"] = "Binance Bitcoin perpetual futures (BTCUSDT), the largest market for borrowed Bitcoin bets"
    return data


def build_leverage() -> Optional[dict]:
    with _lock:
        cached = _cache.get("btc")
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
    data = _compute()
    if data is not None:
        with _lock:
            _cache["btc"] = (time.monotonic(), data)
    elif cached:
        return cached[1]   # Binance briefly unreachable: keep the last reading
    return data
