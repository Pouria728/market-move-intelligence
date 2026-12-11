"""How people feel about an asset right now - from free, openly served sources.

Two readings, each labelled with exactly who it describes:

- Crypto Fear & Greed index (alternative.me), BTC only: a daily 0-100 score
  built from crypto volatility, momentum, social media, dominance and search
  trends. Comes with its own history, so "lowest in N days" and the change
  since last week are read straight from it.
- Stocktwits, both assets: the share of recent posts about the asset that
  their authors tagged Bullish, out of those tagged either way. This crowd
  leans bullish most of the time, so a raw share says little on its own.
  Every reading is stored (dbo.Crowd_Mood_Snapshots) and judged against
  this crowd's own recent normal once enough history has built up; until
  then the dashboard says it is still learning what normal looks like.

Sources are fetched at most every CACHE_FOR per asset, only while someone
is looking at the dashboard.
"""

import datetime
import json
import logging
import statistics
import threading
import urllib.parse
import urllib.request
from typing import Optional

from . import db

UTC = datetime.timezone.utc
USER_AGENT = "MarketMoveDashboard/1.0"
CACHE_FOR = datetime.timedelta(minutes=30)
# A failed read is retried sooner, so a brief outage doesn't blank the
# section for half an hour.
RETRY_FAILED_AFTER = datetime.timedelta(minutes=5)

FEAR_GREED_URL = "https://api.alternative.me/fng/"
FEAR_GREED_HISTORY_DAYS = 365
# Only worth saying "the lowest/highest in N days" when it's been a while.
MIN_EXTREME_DAYS = 14

STOCKTWITS_URL = "https://api.stocktwits.com/api/2/streams/symbol/{symbol}.json"
STOCKTWITS_SYMBOLS = {"BTC": "BTC.X", "NVDA": "NVDA"}
# 30 posts a page. Kept low: a free, unauthenticated source that briefly
# refused us (403) after many requests in one afternoon.
STOCKTWITS_PAGES = 3
# Fewer tagged posts than this is too thin to report as a share.
MIN_TAGGED_POSTS = 25
# What it takes before a reading is judged against this crowd's normal.
BASELINE_LOOKBACK = datetime.timedelta(days=14)
MIN_BASELINE_SNAPSHOTS = 24
MIN_BASELINE_SPAN = datetime.timedelta(days=3)
# Rank of the current share among the stored ones (share of them it beats).
MUCH_ABOVE = 0.9
ABOVE = 0.7
BELOW = 0.3
MUCH_BELOW = 0.1

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_cache_lock = threading.Lock()


def _get_json(url: str, params: Optional[dict] = None):
    full = f"{url}?{urllib.parse.urlencode(params)}" if params else url
    request = urllib.request.Request(full, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read())


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(UTC).replace(tzinfo=None)


def _band(rank: float) -> str:
    if rank >= MUCH_ABOVE:
        return "much_above"
    if rank >= ABOVE:
        return "above"
    if rank <= MUCH_BELOW:
        return "much_below"
    if rank <= BELOW:
        return "below"
    return "normal"


def _fear_greed() -> dict:
    rows = _get_json(FEAR_GREED_URL, {"limit": FEAR_GREED_HISTORY_DAYS})["data"]
    values = [int(r["value"]) for r in rows]  # newest first
    if not values:
        return {"Available": False}

    today = values[0]
    lowest_in = highest_in = 0
    for earlier in values[1:]:
        if earlier <= today:
            break
        lowest_in += 1
    for earlier in values[1:]:
        if earlier >= today:
            break
        highest_in += 1

    def days_ago(n: int) -> Optional[int]:
        return values[n] if len(values) > n else None

    def reading(index: int) -> dict:
        row = rows[index]
        return {
            "Value": int(row["value"]),
            "Label": row["value_classification"],
            "Date": datetime.datetime.fromtimestamp(int(row["timestamp"]), UTC).date().isoformat(),
        }

    # The small history table under the meter: today, yesterday, a week and
    # a month ago, plus the lowest and highest reading in the history served.
    history = [
        {"Days_Ago": n, **reading(n)}
        for n in (0, 1, 7, 30)
        if len(rows) > n
    ]
    low_index = min(range(len(values)), key=lambda i: (values[i], i))
    high_index = max(range(len(values)), key=lambda i: (values[i], -i))

    return {
        "Available": True,
        "Value": today,
        "Label": rows[0]["value_classification"],
        "As_Of_UTC": datetime.datetime.fromtimestamp(int(rows[0]["timestamp"]), UTC).replace(tzinfo=None),
        "Yesterday": days_ago(1),
        "Week_Ago": days_ago(7),
        "Month_Ago": days_ago(30),
        "Lowest_In_Days": lowest_in if lowest_in >= MIN_EXTREME_DAYS else None,
        "Highest_In_Days": highest_in if highest_in >= MIN_EXTREME_DAYS else None,
        "History": history,
        "Range_Days": len(values),
        "Range_Low": reading(low_index),
        "Range_High": reading(high_index),
        "Source": "alternative.me Crypto Fear & Greed Index",
    }


def _parse_time(text: str) -> datetime.datetime:
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def _fetch_stocktwits(symbol: str) -> Optional[dict]:
    posts = []
    params: dict = {}
    for page in range(STOCKTWITS_PAGES):
        try:
            payload = _get_json(STOCKTWITS_URL.format(symbol=STOCKTWITS_SYMBOLS[symbol]), params or None)
        except Exception:
            if page == 0:
                raise
            break  # keep the pages already read
        posts.extend(payload.get("messages", []))
        cursor = payload.get("cursor") or {}
        if not cursor.get("more") or not cursor.get("max"):
            break
        params = {"max": cursor["max"]}
    if not posts:
        return None

    tags = [((p.get("entities") or {}).get("sentiment") or {}).get("basic") for p in posts]
    times = [_parse_time(p["created_at"]) for p in posts]
    return {
        "Posts": len(posts),
        "Bullish_Posts": tags.count("Bullish"),
        "Bearish_Posts": tags.count("Bearish"),
        "Oldest_Post_UTC": min(times),
        "Newest_Post_UTC": max(times),
    }


def _store_snapshot(symbol: str, snap: dict) -> None:
    with db.get_connection() as conn:
        conn.cursor().execute(
            """
            INSERT INTO dbo.Crowd_Mood_Snapshots
                (Asset_Symbol, Source, Taken_At_UTC, Posts, Bullish_Posts, Bearish_Posts, Oldest_Post_UTC, Newest_Post_UTC)
            VALUES (?, 'stocktwits', ?, ?, ?, ?, ?, ?)
            """,
            (symbol, _utc_now(), snap["Posts"], snap["Bullish_Posts"], snap["Bearish_Posts"],
             snap["Oldest_Post_UTC"], snap["Newest_Post_UTC"]),
        )
        conn.commit()


def _bullish_share(bullish: int, bearish: int) -> Optional[float]:
    tagged = bullish + bearish
    return bullish / tagged if tagged >= MIN_TAGGED_POSTS else None


def _stocktwits(symbol: str) -> dict:
    snap = _fetch_stocktwits(symbol)
    if snap is None:
        return {"Available": False, "Reason": "no_posts"}
    _store_snapshot(symbol, snap)

    tagged = snap["Bullish_Posts"] + snap["Bearish_Posts"]
    share = _bullish_share(snap["Bullish_Posts"], snap["Bearish_Posts"])
    if share is None:
        return {"Available": False, "Reason": "too_few_tagged", "Tagged_Posts": tagged}

    history = db.fetch_all_raw(
        """
        SELECT Taken_At_UTC, Bullish_Posts, Bearish_Posts
        FROM dbo.Crowd_Mood_Snapshots
        WHERE Asset_Symbol = ? AND Source = 'stocktwits' AND Taken_At_UTC >= ? AND Taken_At_UTC < ?
        ORDER BY Taken_At_UTC
        """,
        (symbol, _utc_now() - BASELINE_LOOKBACK, _utc_now() - datetime.timedelta(minutes=1)),
    )
    earlier = [
        (row["Taken_At_UTC"], _bullish_share(row["Bullish_Posts"], row["Bearish_Posts"]))
        for row in history
    ]
    earlier = [(t, s) for t, s in earlier if s is not None]
    baseline_ready = (
        len(earlier) >= MIN_BASELINE_SNAPSHOTS and earlier[-1][0] - earlier[0][0] >= MIN_BASELINE_SPAN
    )
    shares = [s for _, s in earlier]

    return {
        "Available": True,
        "Bullish_Percent": round(share * 100),
        "Tagged_Posts": tagged,
        "Bullish_Posts": snap["Bullish_Posts"],
        "Bearish_Posts": snap["Bearish_Posts"],
        "Posts": snap["Posts"],
        "Baseline_Needed": MIN_BASELINE_SNAPSHOTS,
        "Span_Minutes": max(1, round((snap["Newest_Post_UTC"] - snap["Oldest_Post_UTC"]).total_seconds() / 60)),
        "Newest_Post_UTC": snap["Newest_Post_UTC"],
        "Baseline_Ready": baseline_ready,
        "Baseline_Snapshots": len(earlier),
        "Usual_Bullish_Percent": round(statistics.median(shares) * 100) if baseline_ready else None,
        "Versus_Usual": _band(sum(1 for s in shares if s < share) / len(shares)) if baseline_ready else None,
        "Source": "Stocktwits posts tagged Bullish or Bearish by their authors",
    }


def store_snapshot_if_due(symbol: str) -> bool:
    """Called by the background collector (python -m app.collect_background)
    so the Stocktwits "usual level" keeps learning while nobody has the
    dashboard open. Takes at most one reading per CACHE_FOR, counting
    readings the dashboard itself stored, so Stocktwits is asked no more
    often than before. Returns True when a reading was stored."""
    last = db.fetch_all_raw(
        """
        SELECT MAX(Taken_At_UTC) AS Last_Taken
        FROM dbo.Crowd_Mood_Snapshots
        WHERE Asset_Symbol = ? AND Source = 'stocktwits'
        """,
        (symbol,),
    )
    last_taken = last[0]["Last_Taken"] if last else None
    if last_taken is not None and _utc_now() - last_taken < CACHE_FOR:
        return False
    snap = _fetch_stocktwits(symbol)
    if snap is None:
        return False
    _store_snapshot(symbol, snap)
    return True


def _safe(reader, *args) -> dict:
    try:
        return reader(*args)
    except Exception:
        logging.getLogger(__name__).exception("crowd mood source failed: %s", reader.__name__)
        return {"Available": False, "Reason": "source_unreachable"}


def build_crowd_mood(symbol: str) -> dict:
    now = datetime.datetime.now()
    with _cache_lock:
        cached = _cache.get(symbol)
        if cached:
            failed = any(
                isinstance(part, dict) and part.get("Reason") == "source_unreachable"
                for part in (cached[1]["Fear_Greed"], cached[1]["Stocktwits"])
            )
            if now - cached[0] < (RETRY_FAILED_AFTER if failed else CACHE_FOR):
                return cached[1]

        result = {
            "Asset_Symbol": symbol,
            "Fear_Greed": _safe(_fear_greed) if symbol == "BTC" else None,
            "Stocktwits": _safe(_stocktwits, symbol),
        }
        _cache[symbol] = (now, result)
        return result
