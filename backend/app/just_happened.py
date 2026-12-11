"""Just happened: scheduled events of the last two days (Fed decision,
inflation / jobs / spending reports, Nvidia earnings), with

  - what came out: the first important headline in our feed that reports the
    result (matched by keywords for that kind of event, within 12 hours);
  - how this asset reacted in the first hour, compared with a normal hour
    that starts at the same clock time (median of the last 60 days without a
    scheduled event);
  - how far it has moved since the event, up to the latest price.

Raw price moves, not benchmark-adjusted: these events move the whole market,
and that IS the reaction a reader asks about. For Nvidia, pre-market and
after-hours prices are used when we have them, so an 8:30 New York report is
measured from 8:30, not from the 9:30 open.
"""

import bisect
import datetime
import re
import statistics
import threading
from typing import Optional

from . import db, market_hours

LOOKBACK = datetime.timedelta(hours=48)
OUTCOME_WINDOW = datetime.timedelta(hours=12)
HOUR = datetime.timedelta(hours=1)
MAX_GAP = datetime.timedelta(minutes=30)
NORMAL_DAYS = 60
MIN_NORMAL = 15
CACHE_FOR = datetime.timedelta(minutes=5)
ONLY_FOR = {"nvda_earnings": "NVDA"}

# Words a headline must contain to count as reporting the result.
OUTCOME_WORDS = {
    "fed": r"\b(fed|fomc|powell|interest rates?|rate (cut|hike|decision)|rates? (unchanged|on hold)|raises rates|cuts rates|holds rates)\b",
    "cpi": r"\b(cpi|inflation|consumer prices?)\b",
    "jobs": r"\b(payrolls?|jobs report|unemployment|jobless|hiring)\b",
    "pce": r"\b(pce|consumer spending|personal (income|spending))\b",
    "nvda_earnings": r"\b(earnings|revenue|results|quarter|guidance|forecast)\b",
}

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


class PriceSeries:
    """Every price we have for one asset, oldest first. For Nvidia the 5-minute
    extended-hours bars are merged in, so pre-market and after-hours moments
    have prices too."""

    def __init__(self, times: list, prices: list):
        pairs = sorted(zip(times, prices))
        self.times = [t for t, _ in pairs]
        self.prices = [p for _, p in pairs]

    @classmethod
    def load(cls, symbol: str, since: datetime.datetime) -> "PriceSeries":
        rows = db.fetch_all_raw(
            "SELECT Record_Time AS T, Price FROM dbo.Market_Prices WHERE Asset_Symbol = ? AND Record_Time >= ?",
            (symbol, since),
        )
        if symbol == "NVDA":
            rows += db.fetch_all_raw(
                "SELECT Bar_End_Local AS T, Price FROM dbo.Market_Prices_Extended WHERE Asset_Symbol = ? AND Bar_End_Local >= ?",
                (symbol, since),
            )
        return cls([r["T"] for r in rows], [float(r["Price"]) for r in rows])

    def at(self, moment: datetime.datetime) -> Optional[float]:
        """Last price at or before `moment`, no older than MAX_GAP."""
        i = bisect.bisect_right(self.times, moment) - 1
        if i < 0 or moment - self.times[i] > MAX_GAP:
            return None
        return self.prices[i]

    def latest(self) -> Optional[tuple]:
        return (self.times[-1], self.prices[-1]) if self.times else None


def _change(before: Optional[float], after: Optional[float]) -> Optional[float]:
    if before is None or after is None or before == 0:
        return None
    return (after - before) / before * 100


def _trades_at(symbol: str, moment: datetime.datetime) -> bool:
    if symbol != "NVDA":
        return True
    ny = market_hours._to_new_york(moment)
    return market_hours.is_trading_day(ny.date()) and datetime.time(4, 0) <= ny.time() < datetime.time(20, 0)


def reaction_start(symbol: str, event_time: datetime.datetime, prices: PriceSeries) -> Optional[datetime.datetime]:
    """When the asset could first react: the event time itself, or for Nvidia
    while nothing trades, the first price after it."""
    if _trades_at(symbol, event_time):
        return event_time
    i = bisect.bisect_right(prices.times, event_time)
    return prices.times[i] if i < len(prices.times) else None


def normal_hour(symbol: str, start: datetime.datetime, prices: PriceSeries, busy_days: set) -> Optional[float]:
    """Median size of a one-hour move starting at the same clock time on
    recent days without a scheduled event."""
    moves = []
    for back in range(1, NORMAL_DAYS + 1):
        moment = start - datetime.timedelta(days=back)
        if moment.date() in busy_days or not _trades_at(symbol, moment):
            continue
        if symbol == "NVDA" and not _trades_at(symbol, moment + HOUR):
            continue
        move = _change(prices.at(moment), prices.at(moment + HOUR))
        if move is not None:
            moves.append(abs(move))
    return statistics.median(moves) if len(moves) >= MIN_NORMAL else None


def compare_label(first_hour: Optional[float], usual: Optional[float]) -> Optional[str]:
    """'much bigger' / 'bigger' / 'about normal' / 'smaller' than a normal hour."""
    if first_hour is None or not usual:
        return None
    ratio = abs(first_hour) / usual
    if ratio >= 3:
        return "much_bigger"
    if ratio >= 1.5:
        return "bigger"
    if ratio >= 0.67:
        return "normal"
    return "smaller"


def pick_outcome(kind: str, event_time: datetime.datetime, headlines: list[dict]) -> Optional[dict]:
    """The first headline after the event that reports its result. High
    importance beats Medium; earlier beats later."""
    pattern = OUTCOME_WORDS.get(kind)
    if not pattern:
        return None
    words = re.compile(pattern, re.IGNORECASE)
    found = [
        h for h in headlines
        if event_time <= h["Published_Time"] <= event_time + OUTCOME_WINDOW
        and h.get("Importance") in ("High", "Medium")
        and words.search(h.get("Article_Title") or "")
    ]
    if not found:
        return None
    found.sort(key=lambda h: (h["Importance"] != "High", h["Published_Time"]))
    best = found[0]
    return {
        "title": best["Article_Title"],
        "source": best.get("Source_Name"),
        "url": best.get("Source_URL"),
        "time": best["Published_Time"].astimezone().isoformat(),
    }


def _compute(symbol: str, now: datetime.datetime) -> dict:
    events = db.fetch_all_raw(
        """
        SELECT Event_Kind, Event_Time_Local, Title, Source_Name, Source_URL
        FROM dbo.Economic_Events
        WHERE Event_Time_Local BETWEEN ? AND ?
        ORDER BY Event_Time_Local DESC
        """,
        (now - LOOKBACK, now),
    )
    events = [e for e in events if ONLY_FOR.get(e["Event_Kind"], symbol) == symbol]
    if not events:
        return {"symbol": symbol, "events": []}

    all_events = db.fetch_all_raw(
        "SELECT Event_Time_Local FROM dbo.Economic_Events WHERE Event_Time_Local >= ?",
        (now - datetime.timedelta(days=NORMAL_DAYS + 2),),
    )
    busy_days = {e["Event_Time_Local"].date() for e in all_events}
    prices = PriceSeries.load(symbol, now - datetime.timedelta(days=NORMAL_DAYS + 3))
    headlines = db.fetch_all_raw(
        """
        SELECT Article_Title, Source_Name, Source_URL, Published_Time, Importance
        FROM dbo.Market_Signals
        WHERE Published_Time BETWEEN ? AND ?
        """,
        (now - LOOKBACK, now),
    )
    latest = prices.latest()

    out = []
    for e in events:
        start = reaction_start(symbol, e["Event_Time_Local"], prices)
        before = prices.at(start) if start else None
        first_hour = None
        if start and start + HOUR <= now:
            first_hour = _change(before, prices.at(start + HOUR))
        since = _change(before, latest[1]) if latest and start and latest[0] > start else None
        usual = normal_hour(symbol, start, prices, busy_days) if start else None
        out.append({
            "kind": e["Event_Kind"],
            "title": e["Title"],
            "time": e["Event_Time_Local"].astimezone().isoformat(),
            "reactionStart": start.astimezone().isoformat() if start else None,
            "delayedByClosedMarket": bool(start and start != e["Event_Time_Local"]),
            "firstHourPercent": None if first_hour is None else round(first_hour, 2),
            "normalHourPercent": None if usual is None else round(usual, 2),
            "compared": compare_label(first_hour, usual),
            "sincePercent": None if since is None else round(since, 2),
            "sinceTime": latest[0].astimezone().isoformat() if latest else None,
            "outcome": pick_outcome(e["Event_Kind"], e["Event_Time_Local"], headlines),
            "source": e["Source_Name"],
            "sourceUrl": e["Source_URL"],
        })
    return {"symbol": symbol, "events": out}


def build_just_happened(symbol: str) -> dict:
    now = datetime.datetime.now()
    with _lock:
        hit = _cache.get(symbol)
        if hit and now - hit[0] < CACHE_FOR:
            return hit[1]
    data = _compute(symbol, now)
    with _lock:
        _cache[symbol] = (now, data)
    return data
