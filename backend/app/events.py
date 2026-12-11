"""Coming up: the next scheduled events that tend to move both assets, each
with a countdown and with what each asset did the previous times.

"The previous times" (per event kind, per asset):
  - the move from just before the release to one day later, measured exactly
    like a headline (impact._measurement_plan: for Nvidia, a release outside
    market hours is measured from the last close to the same time on the
    next trading day after the open);
  - compared with ordinary days: the same measurement starting at the same
    clock time on days with no scheduled event (the day before and after an
    event are left out too);
  - "bigger than usual" needs more than half of the event days to beat the
    ordinary-day median - an exact binomial test against 50% at the 5%
    level. With fewer than MIN_PAST cases nothing is called.

Raw price moves, not benchmark-adjusted: these events move the whole market,
and that IS the effect a reader wants to know about.
"""

import bisect
import datetime
import statistics
import threading
from typing import Optional

from . import db, impact
from .news_types import SIGNIFICANCE, _binomial_tail

CACHE_FOR = datetime.timedelta(minutes=10)
HORIZON = datetime.timedelta(days=21)      # how far ahead the list looks
MIN_PAST = 5
SYMBOLS = ("BTC", "NVDA")
EARNINGS_GAP = datetime.timedelta(days=91)  # Nvidia reports about every 13 weeks

WHAT_IT_IS = {
    "fed": "The Fed sets US interest rates. Cheaper money tends to help risky assets like tech stocks and Bitcoin; a surprise either way can move both.",
    "cpi": "How fast prices rose last month. Hotter than expected makes rate cuts less likely, which usually weighs on tech stocks and Bitcoin.",
    "jobs": "How many jobs the US added last month. It shapes what the Fed does next.",
    "pce": "Americans' spending and the Fed's preferred inflation measure.",
    "nvda_earnings": "Nvidia's quarterly results and its forecast for the next quarter.",
}

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


class _Prices:
    def __init__(self, symbol: str):
        rows = db.fetch_all_raw(
            "SELECT Record_Time, Price FROM dbo.Market_Prices WHERE Asset_Symbol = ? ORDER BY Record_Time",
            (symbol,),
        )
        self.times = [r["Record_Time"] for r in rows]
        self.prices = [float(r["Price"]) for r in rows]

    def at_or_before(self, moment, oldest) -> Optional[float]:
        i = bisect.bisect_right(self.times, moment) - 1
        if i < 0 or self.times[i] < oldest:
            return None
        return self.prices[i]

    def near_after(self, moment, latest) -> Optional[float]:
        i = bisect.bisect_left(self.times, moment)
        if i >= len(self.times) or self.times[i] > latest:
            return None
        return self.prices[i]


def _move(symbol: str, prices: _Prices, moment: datetime.datetime, now: datetime.datetime) -> Optional[float]:
    start, oldest, may_follow, targets = impact._measurement_plan(symbol, moment)
    target = targets[24]
    if target > now:
        return None
    before = prices.at_or_before(start, oldest)
    if before is None and may_follow:
        before = prices.near_after(start, start + impact.MAX_PRICE_GAP)
    after = prices.at_or_before(target, target - impact.MAX_PRICE_GAP)
    if after is None:
        # Target right at the open: the first price comes a few minutes later.
        after = prices.near_after(target, target + impact.MAX_PRICE_GAP)
    if before is None or after is None or before == 0:
        return None
    return (after - before) / before * 100


def _history(symbol: str, prices: _Prices, kind: str, past: list[datetime.datetime], now) -> dict:
    moves = [(t, _move(symbol, prices, t, now)) for t in past]
    moves = [(t, m) for t, m in moves if m is not None]
    out = {"cases": len(moves), "verdict": "too_few", "last": [
        {"time": t.astimezone().isoformat(), "changePercent": round(m, 2)} for t, m in moves[-3:][::-1]
    ]}
    if not moves or not prices.times:
        return out

    # Ordinary days: same clock time, no scheduled event within a day.
    event_days = set()
    for t in past:
        for d in (-1, 0, 1):
            event_days.add((t + datetime.timedelta(days=d)).date())
    clock = past[-1].time()
    ordinary, day = [], prices.times[0].date() + datetime.timedelta(days=1)
    while day < now.date():
        if day not in event_days and (symbol == "BTC" or day.weekday() < 5):
            m = _move(symbol, prices, datetime.datetime.combine(day, clock), now)
            if m is not None:
                ordinary.append(abs(m))
        day += datetime.timedelta(days=1)
    if len(ordinary) < 20:
        return out

    typical_event = statistics.median(abs(m) for _, m in moves)
    typical_day = statistics.median(ordinary)
    out.update({
        "typicalMovePercent": round(typical_event, 2),
        "ordinaryDayPercent": round(typical_day, 2),
    })
    if len(moves) >= MIN_PAST:
        above = sum(1 for _, m in moves if abs(m) > typical_day)
        p = _binomial_tail(above, len(moves), 0.5, True)
        out["aboveOrdinary"] = above
        out["verdict"] = "bigger" if p < SIGNIFICANCE else "not_clearly"
    return out


def _compute(now: datetime.datetime) -> dict:
    rows = db.fetch_all_raw(
        "SELECT Event_Kind, Event_Time_Local, Title, Source_Name, Source_URL FROM dbo.Economic_Events ORDER BY Event_Time_Local",
        (),
    )
    by_kind: dict[str, list[dict]] = {}
    for r in rows:
        by_kind.setdefault(r["Event_Kind"], []).append(r)
    prices = {s: _Prices(s) for s in SYMBOLS}

    upcoming = []
    for kind, events in by_kind.items():
        future = [e for e in events if e["Event_Time_Local"] > now]
        past = [e["Event_Time_Local"] for e in events if e["Event_Time_Local"] <= now]
        if past and prices["BTC"].times:
            past = [t for t in past if t >= prices["BTC"].times[0]]
        history = None
        if future:
            history = {s: _history(s, prices[s], kind, past, now) for s in SYMBOLS} if past else None
        # Fed: always show the next decision; others: within the horizon.
        shown = [e for e in future if e["Event_Time_Local"] - now <= HORIZON][:2]
        if not shown and future and kind in ("fed", "nvda_earnings"):
            shown = future[:1]
        for e in shown:
            upcoming.append({
                "kind": kind,
                "title": e["Title"],
                "time": e["Event_Time_Local"].astimezone().isoformat(),
                "estimated": False,
                "whatItIs": WHAT_IT_IS.get(kind, ""),
                "source": e["Source_Name"],
                "sourceUrl": e["Source_URL"],
                "history": history,
            })
        if kind == "nvda_earnings" and not future and events:
            # Not announced yet: say roughly when, without a fake countdown.
            guess = events[-1]["Event_Time_Local"] + EARNINGS_GAP
            while guess <= now:
                guess += EARNINGS_GAP
            upcoming.append({
                "kind": kind,
                "title": "Nvidia earnings report",
                "time": guess.astimezone().isoformat(),
                "estimated": True,
                "whatItIs": WHAT_IT_IS[kind],
                "source": "Estimated from Nvidia's usual 13-week rhythm",
                "sourceUrl": None,
                "history": {s: _history(s, prices[s], kind, past, now) for s in SYMBOLS} if past else None,
            })

    upcoming.sort(key=lambda e: e["time"])
    return {"generatedAt": now.astimezone().isoformat(), "events": upcoming}


def build_upcoming_events() -> dict:
    now = datetime.datetime.now()
    with _lock:
        hit = _cache.get("all")
        if hit and now - hit[0] < CACHE_FOR:
            return hit[1]
    data = _compute(now)
    with _lock:
        _cache["all"] = (now, data)
    return data
