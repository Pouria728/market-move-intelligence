"""How big an ordinary move is - measured from the time just before each
headline, not once for all time.

A move only counts as the news's effect if it is bigger than the asset's
normal wobble: a size ordinary moves pass only 1 time in 20. The wobble used to be one number per asset,
measured once (2026-10-28). Markets don't keep one temperature: by December
Bitcoin's ordinary day-to-day spread had about doubled, so the fixed bar was
counting ordinary turbulence as news. This is the standard event-study fix:
an estimation window just before each event.

How: every hour (BTC) or every hour of the regular session (NVDA) we take
the same reading the news measurement takes - the asset's move over the
next hour / next trading day minus its peers' move over the same window -
whether or not there was news. The wobble for a headline at time T is the
size that 95% of those readings stayed within (their window ended before T,
within the WINDOW_DAYS before it). Taken straight from the readings rather
than as 1.96 x standard deviation: market moves have fat tails, and with the
formula ordinary NVDA hours passed the bar 8% of the time, not 5%. The headline's own window is never part of its own
yardstick. With too few readings (the first weeks of data) it falls back to
impact's fixed table.
"""

import bisect
import datetime
import math
import threading
import time
from typing import Optional

from . import db, market_hours

WINDOW_DAYS = 60
MIN_SAMPLES = {1: 150, 24: 150}
MAX_GAP = datetime.timedelta(minutes=30)
CACHE_SECONDS = 1800
HOURLY_SOURCES = {"yahoo-1h-hist"}

_models: dict[str, tuple[float, "NoiseModel"]] = {}
_lock = threading.Lock()


class _Series:
    def __init__(self, times: list, values: list):
        self.times, self.values = times, values

    def at_or_before(self, moment, oldest):
        i = bisect.bisect_right(self.times, moment) - 1
        if i >= 0 and self.times[i] >= oldest:
            return self.values[i]
        return self.nearest(moment)

    def nearest(self, moment):
        i = bisect.bisect_left(self.times, moment)
        best = None
        for j in (i - 1, i):
            if 0 <= j < len(self.times):
                gap = abs(self.times[j] - moment)
                if gap <= MAX_GAP and (best is None or gap < best[0]):
                    best = (gap, self.values[j])
        return best[1] if best else None


def _change(series: _Series, start, end) -> Optional[float]:
    a = series.at_or_before(start, start - MAX_GAP)
    b = series.nearest(end)
    if a is None or b is None or a == 0:
        return None
    return (b - a) / a * 100


class NoiseModel:
    """Readings of the asset's own (peer-adjusted) move at regular times, and
    a rolling standard deviation over them."""

    def __init__(self, ends: dict[int, list], values: dict[int, list]):
        # Per horizon: window END times (sorted) and the reading for each,
        # with running sums so any window's spread is O(log n).
        self.ends = ends
        self.values = values
        self._bar_cache: dict = {}
        self.sums = {}
        for h, vals in values.items():
            s, s2 = [0.0], [0.0]
            for v in vals:
                s.append(s[-1] + v)
                s2.append(s2[-1] + v * v)
            self.sums[h] = (s, s2)

    def spread(self, horizon: int, before: datetime.datetime) -> Optional[float]:
        """Standard deviation of the readings whose window ended in the
        WINDOW_DAYS before `before`."""
        ends = self.ends.get(horizon)
        if not ends:
            return None
        hi = bisect.bisect_left(ends, before)
        lo = bisect.bisect_left(ends, before - datetime.timedelta(days=WINDOW_DAYS))
        n = hi - lo
        if n < MIN_SAMPLES[horizon]:
            return None
        s, s2 = self.sums[horizon]
        mean = (s[hi] - s[lo]) / n
        var = (s2[hi] - s2[lo]) / n - mean * mean
        return math.sqrt(max(var, 0.0))

    def bar(self, horizon: int, before: datetime.datetime, raw: bool = False) -> Optional[float]:
        """The size 95% of ordinary readings stayed within, over the
        WINDOW_DAYS before `before` - so ordinary moves pass it 1 time in 20.
        raw=True: the plain price move (for the AI's mood forecasts, which
        are about the price itself, not the news's share of it). None with
        too few readings."""
        series = f"raw{horizon}" if raw else horizon
        ends = self.ends.get(series)
        if not ends:
            return None
        hi = bisect.bisect_left(ends, before)
        lo = bisect.bisect_left(ends, before - datetime.timedelta(days=WINDOW_DAYS))
        if hi - lo < MIN_SAMPLES[horizon]:
            return None
        key = (series, lo, hi)
        if key not in self._bar_cache:
            sizes = sorted(abs(v) for v in self.values[series][lo:hi])
            self._bar_cache[key] = sizes[math.ceil(0.95 * len(sizes)) - 1]
        return self._bar_cache[key]


def _load(symbol: str, peers: list[str]):
    rows = db.fetch_all_raw(
        "SELECT Price, Record_Time FROM dbo.Market_Prices WHERE Asset_Symbol = ? ORDER BY Record_Time", (symbol,)
    )
    own = _Series([r["Record_Time"] for r in rows], [float(r["Price"]) for r in rows])
    bench_day, bench_hour = [], []
    for ticker in peers:
        rows = db.fetch_all_raw(
            "SELECT Value, Record_Time, Source FROM dbo.Macro_Indicators WHERE Indicator_Symbol = ? ORDER BY Record_Time",
            (ticker,),
        )
        bench_day.append(_Series([r["Record_Time"] for r in rows], [float(r["Value"]) for r in rows]))
        precise = [r for r in rows if r["Source"] not in HOURLY_SOURCES]
        bench_hour.append(_Series([r["Record_Time"] for r in precise], [float(r["Value"]) for r in precise]))
    return own, bench_day, bench_hour


def _sample_starts(symbol: str, first: datetime.datetime, last: datetime.datetime, session_traded: bool):
    t = first.replace(minute=0, second=0, microsecond=0) + datetime.timedelta(hours=1)
    hour = datetime.timedelta(hours=1)
    while t <= last:
        if not session_traded or (market_hours.is_open(t) and market_hours.is_open(t + hour - datetime.timedelta(minutes=1))):
            yield t
        t += hour


def build_model(symbol: str, peers: list[str], session_traded: bool) -> NoiseModel:
    own, bench_day, bench_hour = _load(symbol, peers)
    ends: dict = {1: [], 24: [], "raw1": [], "raw24": []}
    values: dict = {1: [], 24: [], "raw1": [], "raw24": []}
    if not own.times:
        return NoiseModel(ends, values)
    hour = datetime.timedelta(hours=1)
    for start in _sample_starts(symbol, own.times[0], own.times[-1], session_traded):
        targets = {
            1: start + hour,
            24: market_hours.same_time_next_trading_day(start) if session_traded else start + 24 * hour,
        }
        for h, end in targets.items():
            if end > own.times[-1]:
                continue
            raw = _change(own, start, end)
            if raw is None:
                continue
            ends[f"raw{h}"].append(end)
            values[f"raw{h}"].append(raw)
            peers_now = [c for c in (_change(b, start, end) for b in (bench_hour if h == 1 else bench_day)) if c is not None]
            if not peers_now:
                continue
            ends[h].append(end)
            values[h].append(raw - sum(peers_now) / len(peers_now))
    return NoiseModel(ends, values)


def model_for(symbol: str, peers: list[str], session_traded: bool) -> NoiseModel:
    with _lock:
        cached = _models.get(symbol)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
    model = build_model(symbol, peers, session_traded)
    with _lock:
        _models[symbol] = (time.monotonic(), model)
    return model
