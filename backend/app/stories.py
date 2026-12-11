"""Ongoing stories: the 2-3 sagas running through an asset's news right now.

The signal AI gives each headline a short story label, reusing the label of a
story it has already seen (Market_Signals.Story, from 2026-12-08). Everything
else here is counted, not written by the AI:

  - when the story started (its first headline) and its latest headline;
  - whether it is heating up or cooling down: headlines per day in the last
    3 days against the days before (x1.5 or more = heating up, half or less =
    cooling down); a story first seen in the last 3 days is "new";
  - which way its headlines lean (Bullish vs Bearish as the AI tagged them);
  - what its headlines measurably did to the price: the same benchmark-
    adjusted next-day move as everywhere else, clean windows only, one count
    per price move.
"""

import datetime
import statistics
import threading
from collections import defaultdict

from . import db, impact

CACHE_FOR = datetime.timedelta(minutes=10)
LOOKBACK = datetime.timedelta(days=21)
RECENT = datetime.timedelta(days=3)
MAX_STORIES = 3
MIN_HEADLINES = 2  # one headline is an event, not a story
SAME_MOVE_SPAN = datetime.timedelta(hours=1)

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


def _status(first, last, recent_count, earlier_count, now) -> str:
    recent_start = now - RECENT
    if last < recent_start:
        return "gone_quiet"
    if first >= recent_start:
        return "new"
    earlier_days = max(1.0, (recent_start - first).total_seconds() / 86400)
    recent_rate = recent_count / (RECENT.total_seconds() / 86400)
    earlier_rate = earlier_count / earlier_days
    if earlier_rate == 0 or recent_rate >= 1.5 * earlier_rate:
        return "heating_up"
    if recent_rate <= 0.5 * earlier_rate:
        return "cooling_down"
    return "steady"


def _measured_moves(entries: list[dict]) -> list[float]:
    clean = sorted(
        (e for e in entries
         if e["Change_24h_Percent"] is not None
         and not e.get("Later_News_In_Day") and not e.get("Closed_Market_Mixed")),
        key=lambda e: e["Measured_From"],
    )
    groups, start = [], None
    for e in clean:
        t = datetime.datetime.fromisoformat(e["Measured_From"])
        if start is None or t - start > SAME_MOVE_SPAN:
            groups.append([])
            start = t
        groups[-1].append(e["Change_24h_Percent"])
    return [statistics.median(g) for g in groups]


def _compute(symbol: str) -> dict:
    now = datetime.datetime.now()  # Market_Signals times are local
    first_label = db.fetch_one(
        "SELECT MIN(COALESCE(Published_Time, Record_Time)) AS First_Labelled "
        "FROM dbo.Market_Signals WHERE Story IS NOT NULL AND Story <> N''"
    )
    entries = [
        e for e in impact.build_news_impact(symbol, limit=100000)
        if e.get("Story") and datetime.datetime.fromisoformat(e["Event_Time"]) >= now - LOOKBACK
    ]
    by_story: dict[str, list[dict]] = defaultdict(list)
    names: dict[str, str] = {}
    for e in entries:
        key = e["Story"].strip().lower()
        by_story[key].append(e)
        names.setdefault(key, e["Story"].strip())

    stories = []
    for key, items in by_story.items():
        if len(items) < MIN_HEADLINES:
            continue
        items.sort(key=lambda e: e["Event_Time"])
        times = [datetime.datetime.fromisoformat(e["Event_Time"]) for e in items]
        recent_count = sum(1 for t in times if t >= now - RECENT)
        status = _status(times[0], times[-1], recent_count, len(items) - recent_count, now)
        if status == "gone_quiet":
            continue
        sentiments = [impact.normalize_sentiment(e["Sentiment"]) for e in items]
        moves = _measured_moves(items)
        # Key moments: how it started, plus the latest important turns.
        important = [e for e in items[1:] if e["Importance"] == "High"] or items[1:]
        moments = [items[0]] + important[-2:]
        stories.append({
            "Story": names[key],
            "Status": status,
            "Headlines": len(items),
            "Recent_Headlines": recent_count,
            "Recent_Days": RECENT.days,
            "Started": items[0]["Event_Time"],
            "Latest": items[-1]["Event_Time"],
            "Bullish": sentiments.count("Bullish"),
            "Bearish": sentiments.count("Bearish"),
            "Measured_Moves": len(moves),
            "Typical_Move_Percent": round(statistics.median(abs(m) for m in moves), 2) if moves else None,
            "Biggest_Move_Percent": round(max(moves, key=abs), 2) if moves else None,
            "Moments": [
                {"Title": m["Article_Title"], "Event_Time": m["Event_Time"], "Source_URL": m["Source_URL"],
                 "Sentiment": m["Sentiment"]}
                for m in moments
            ],
        })
    stories.sort(key=lambda s: (-s["Recent_Headlines"], -s["Headlines"]))

    first = first_label["First_Labelled"] if first_label else None
    return {
        "Asset_Symbol": symbol,
        "Tracking_Since": first if isinstance(first, str) else (first.isoformat() if first else None),
        "Benchmark": {"NVDA": "chip stocks", "BTC": "Ethereum and tech stocks"}.get(symbol, "its benchmark"),
        "Stories": stories[:MAX_STORIES],
    }


def build_stories(symbol: str) -> dict:
    now = datetime.datetime.now()
    with _lock:
        cached = _cache.get(symbol)
        if cached and now - cached[0] < CACHE_FOR:
            return cached[1]
    result = _compute(symbol)
    with _lock:
        _cache[symbol] = (now, result)
    return result
