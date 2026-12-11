"""Nvidia -> Bitcoin: when Nvidia clearly moves on its own news, does Bitcoin
follow - beyond what the whole stock market did?

Method (event study, one count per independent window):
  1. Nvidia's own move: impact's Change_vs_Market_*_Percent (Nvidia minus
     QQQ over the same window) for High/Medium headlines that name Nvidia.
     Headlines within an hour count as one move (median).
  2. Bitcoin's own move over the SAME window, minus the part explained by
     the stock market: BTC% - beta x QQQ%. Beta is Bitcoin's typical
     sensitivity to QQQ, estimated from every hour where both have prices.
  3. Windows overlap (Nvidia news comes in bursts), and overlapping windows
     would count the same Bitcoin move several times. So the biggest Nvidia
     moves are taken first and anything starting within one window of an
     already-chosen move is set aside.
  4. "Clear" Nvidia moves are those beyond 1.96 robust standard deviations
     (median absolute deviation) of all its news moves.
  5. Did Bitcoin go the same way? Exact binomial test against a coin flip
     (50%), 5% level. With few cases nothing is called proven.
"""

import bisect
import datetime
import re
import statistics
import threading
from typing import Optional

from . import db, extended_hours, impact, market_hours
from .news_types import SIGNIFICANCE, _binomial_tail

CACHE_FOR = datetime.timedelta(minutes=10)
MAX_GAP = datetime.timedelta(minutes=30)
SAME_MOVE_SPAN = datetime.timedelta(hours=1)
MIN_CLEAR_CASES = 8          # below this, never call it proven
EARLY_SIGN_MIN_CASES = 4
EARLY_SIGN_SHARE = 0.75
HORIZONS = {1: datetime.timedelta(hours=1), 24: datetime.timedelta(hours=24)}

_NVIDIA = re.compile(r"\bnvidia\b|\bnvda\b|jensen huang", re.I)
_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


class _BtcSeries:
    def __init__(self):
        rows = db.fetch_all_raw(
            "SELECT Record_Time, Price FROM dbo.Market_Prices WHERE Asset_Symbol = 'BTC' ORDER BY Record_Time",
            (),
        )
        self.times = [r["Record_Time"] for r in rows]
        self.prices = [float(r["Price"]) for r in rows]

    def at(self, moment: datetime.datetime) -> Optional[float]:
        i = bisect.bisect_right(self.times, moment) - 1
        if i < 0 or moment - self.times[i] > MAX_GAP:
            return None
        return self.prices[i]


def _pct(before: Optional[float], after: Optional[float]) -> Optional[float]:
    if before is None or after is None or before == 0:
        return None
    return (after - before) / before * 100


def _beta(btc: _BtcSeries, qqq: extended_hours.ExtendedSeries) -> Optional[float]:
    """Bitcoin's typical % move per 1% move of QQQ, from hourly changes."""
    if not qqq.times:
        return None
    pairs, hour = [], datetime.timedelta(hours=1)
    t = qqq.times[0]
    while t < qqq.times[-1] - hour:
        q = _pct(qqq.last_at_or_before(t, MAX_GAP), qqq.last_at_or_before(t + hour, MAX_GAP))
        b = _pct(btc.at(t), btc.at(t + hour))
        if q is not None and b is not None and q != 0:
            pairs.append((q, b))
        t += hour
    if len(pairs) < 100:
        return None
    mq = statistics.mean(q for q, _ in pairs)
    mb = statistics.mean(b for _, b in pairs)
    var = sum((q - mq) ** 2 for q, _ in pairs)
    return sum((q - mq) * (b - mb) for q, b in pairs) / var if var else None


def _target(start: datetime.datetime, hours: int) -> datetime.datetime:
    if hours == 1:
        return start + datetime.timedelta(hours=1)
    if market_hours.is_open(start):
        return market_hours.same_time_next_trading_day(start)
    return extended_hours._next_trading_day_same_time(start)


def _robust_bar(values: list[float]) -> Optional[float]:
    if len(values) <= 10:
        return None
    centre = statistics.median(values)
    return 1.96 * 1.4826 * statistics.median(abs(v - centre) for v in values)


def _compute() -> dict:
    btc = _BtcSeries()
    qqq = extended_hours.ExtendedSeries(impact.MARKET_SYMBOL)
    beta = _beta(btc, qqq)
    if beta is None:
        return {"available": False}

    entries = [
        e for e in impact.build_news_impact("NVDA", limit=100000)
        if e.get("Importance") in ("High", "Medium")
        and _NVIDIA.search(e.get("Article_Title") or "")
        and not e.get("Later_News_In_Day") and not e.get("Closed_Market_Mixed")
    ]
    entries.sort(key=lambda e: e["Measured_From"])
    groups, start = [], None
    for e in entries:
        t = datetime.datetime.fromisoformat(e["Measured_From"])
        if start is None or t - start > SAME_MOVE_SPAN:
            groups.append([])
            start = t
        groups[-1].append(e)

    result = {"available": True, "beta": round(beta, 2), "horizons": {}}
    for hours, span in HORIZONS.items():
        field = f"Change_vs_Market_{hours}h_Percent"
        moves = []
        for group in groups:
            values = [e[field] for e in group if e.get(field) is not None]
            if not values:
                continue
            t0 = datetime.datetime.fromisoformat(group[0]["Measured_From"])
            t1 = _target(t0, hours)
            b = _pct(btc.at(t0), btc.at(t1))
            q = _pct(qqq.last_at_or_before(t0, MAX_GAP), qqq.last_at_or_before(t1, MAX_GAP))
            if b is None or q is None:
                continue
            lead = max(group, key=lambda e: {"High": 1}.get(e.get("Importance"), 0))
            moves.append({
                "start": t0,
                "nvidia": statistics.median(values),
                "bitcoin": b - beta * q,
                "bitcoinRaw": b,
                "title": lead.get("Article_Title"),
                "url": lead.get("Source_URL"),
            })

        bar = _robust_bar([m["nvidia"] for m in moves])
        if bar is None:
            result["horizons"][hours] = {"windows": len(moves), "enough": False}
            continue

        chosen = []
        for m in sorted(moves, key=lambda m: -abs(m["nvidia"])):
            if all(abs(m["start"] - c["start"]) >= span for c in chosen):
                chosen.append(m)
        clear = [m for m in chosen if abs(m["nvidia"]) >= bar]
        same = sum(1 for m in clear if m["nvidia"] * m["bitcoin"] > 0)
        p = _binomial_tail(same, len(clear), 0.5, True) if clear else None
        quiet = [abs(m["bitcoin"]) for m in chosen if abs(m["nvidia"]) < bar]

        if len(clear) >= MIN_CLEAR_CASES and p is not None and p < SIGNIFICANCE:
            verdict = "proven"
        elif len(clear) >= EARLY_SIGN_MIN_CASES and same / len(clear) >= EARLY_SIGN_SHARE:
            verdict = "early_sign"
        elif len(clear) >= MIN_CLEAR_CASES:
            verdict = "no_sign"
        else:
            verdict = "too_few"

        result["horizons"][hours] = {
            "enough": True,
            "windows": len(chosen),
            "barPercent": round(bar, 2),
            "clearCases": len(clear),
            "sameDirection": same,
            "pValue": round(p, 3) if p is not None else None,
            "verdict": verdict,
            "typicalBitcoinAfterClear": round(statistics.median(abs(m["bitcoin"]) for m in clear), 2) if clear else None,
            "typicalBitcoinOtherwise": round(statistics.median(quiet), 2) if quiet else None,
            "cases": [
                {
                    "start": m["start"].isoformat(),
                    "nvidiaVsMarket": round(m["nvidia"], 2),
                    "bitcoinBeyondMarket": round(m["bitcoin"], 2),
                    "bitcoinRaw": round(m["bitcoinRaw"], 2),
                    "sameDirection": m["nvidia"] * m["bitcoin"] > 0,
                    "title": m["title"],
                    "sourceUrl": m["url"],
                }
                for m in sorted(clear, key=lambda m: m["start"], reverse=True)
            ],
        }
    first = min((g[0]["Measured_From"] for g in groups), default=None)
    result["since"] = max(first, qqq.times[0].isoformat()) if first and qqq.times else first
    return result


def build_nvidia_to_bitcoin() -> dict:
    now = datetime.datetime.now()
    with _lock:
        hit = _cache.get("all")
        if hit and now - hit[0] < CACHE_FOR:
            return hit[1]
    data = _compute()
    with _lock:
        _cache["all"] = (now, data)
    return data
