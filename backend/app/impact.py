"""Measures what actually happened to price after each news signal.

This is the core of the "news impact history" feature: instead of only
showing what the AI predicted, we look up the real recorded price at the
moment of the signal and again 1h / 24h later (from Market_Prices, the same
table Fetch_Prices.py fills every ~10 minutes) and report the real percent
move - then flag whether that move agreed with the AI's Sentiment call.

For NVDA, which only trades in market sessions, news outside the session is
measured from the next open, and "24h" means one trading day later. NVDA's
move is also measured against the chip sector (SOX) over the same window, and
BTC's against the average of ETH and QQQ (crypto + risk-on sentiment), so a
sector- or market-wide move isn't mistaken for one headline's effect - the
raw move is still kept (Raw_Change_*_Percent) for comparison.
"""

import bisect
import datetime
import re
import statistics
import threading
import time
from collections import Counter
from decimal import Decimal
from typing import Optional

from . import db, extended_hours, market_hours, noise, volume_reaction

# Ordered so the first matching category wins when text mentions more than
# one (e.g. a "chip export ban" hits both Regulation and Technology - we
# want Regulation, the more newsworthy angle, to win).
CATEGORY_RULES = [
    ("Geopolitics / War", r"\bwar\b|\bwars\b|conflict|sanction|military|invasion|missile|troops|geopolit"),
    ("Regulation / Political", r"regulat|congress|senate|president|election|lawsuit|\bsec\b|legal action|export control|white house|government|ban\b|tariff"),
    ("Macro / Fed", r"\bfed\b|federal reserve|interest rate|inflation|\bcpi\b|\bpce\b|jobs report|treasury yield|unemployment|\bgdp\b|rate cut|rate hike"),
    ("Earnings / Guidance", r"earnings|revenue|guidance|quarterly|\beps\b|beat estimates|profit margin|forecast"),
    ("Corporate Deal", r"partnership|acquisition|merger|joint venture|collaborat|contract\b|agreement|deal\b"),
    ("Institutional / ETF", r"\betf\b|institutional|whale|blackrock|fidelity|hedge fund|inflow|outflow|spot bitcoin"),
    ("Supply Chain", r"supply chain|shortage|manufactur|tsmc|foundry|capacity constraint|\bhbm\b|memory chip"),
    ("Technology / Product", r"\bchip\b|\bgpu\b|blackwell|\bcuda\b|ai chip|ai accelerator|product launch|architecture|software platform"),
]


def classify_category(*text_parts: Optional[str]) -> str:
    combined = " ".join(part for part in text_parts if part).lower()

    for label, pattern in CATEGORY_RULES:
        if re.search(pattern, combined):
            return label

    return "Market Structure"

# Stocks only trade in market sessions; crypto trades around the clock.
SESSION_TRADED_ASSETS = {"NVDA"}

# News should be judged against how the asset's broader context moved, not
# its raw price - otherwise a sector- or market-wide move gets credited (or
# blamed) on one headline. NVDA is judged against its chip sector (SOX);
# BTC has no single clean equivalent, so it's judged against the average of
# ETH (crypto bellwether) and QQQ (risk-on/risk-off proxy). Values here are
# Macro_Indicators rows; when a symbol lists more than one, their percent
# changes are averaged (only across whichever have data at that moment).
SECTOR_BENCHMARK = {"NVDA": ["SOX"], "BTC": ["ETH", "QQQ"]}
# Whole-market yardstick for NVDA neighbour news (Market_Prices_Extended,
# filled by app.collect_market_extended).
MARKET_SYMBOL = "QQQ"

# A move has to clear roughly this many standard deviations of the asset's
# own normal noise to be treated as a real confirmation or contradiction of
# the AI's call, instead of an ordinary day-to-day wiggle - ~95% confidence,
# the standard bar in academic event studies. Applied per asset and horizon
# via ABNORMAL_RETURN_STDEV below, since "normal noise" differs by both.
SIGNIFICANCE_Z = 1.96

# Standard deviation of each asset's benchmark-adjusted (abnormal) 1h/24h
# move, measured from its full signal history (2026-10-28 snapshot - not
# live-recomputed; re-measure every few months as more history accumulates).
# A single fixed threshold (the old MEANINGFUL_MOVE_PERCENT = 0.3) turned out
# to be far too lenient for NVDA and for every 24h reading - close to the
# asset's entire normal noise band, not a real signal of anything.
ABNORMAL_RETURN_STDEV = {
    "BTC": {1: 0.195, 24: 0.956},
    "NVDA": {1: 1.043, 24: 1.986},
}

# Fallback for any asset/horizon not in the table above.
DEFAULT_MOVE_THRESHOLD = 0.3


def _fixed_threshold(symbol: str, horizon_hours: int) -> float:
    stdev = ABNORMAL_RETURN_STDEV.get(symbol, {}).get(horizon_hours)
    if stdev is None:
        return DEFAULT_MOVE_THRESHOLD
    return round(SIGNIFICANCE_Z * stdev, 3)


def _move_threshold(
    symbol: str, horizon_hours: int, at: Optional[datetime.datetime] = None, raw: bool = False
) -> float:
    """How big a move must be to count, for news (or a mood, raw=True) at
    `at`: the size ordinary moves stayed within 95% of the time over the 60
    days before it (noise.py), so the bar follows calm and turbulent spells.
    Without `at`, or before enough history exists, the fixed table above."""
    if at is not None and symbol in SECTOR_BENCHMARK:
        model = noise.model_for(symbol, SECTOR_BENCHMARK[symbol], symbol in SESSION_TRADED_ASSETS)
        bar = model.bar(horizon_hours, at, raw=raw)
        if bar is not None:
            return round(bar, 3)
    return _fixed_threshold(symbol, horizon_hours)

# Which Market_Signals rows count as real news about the asset. Drops rows the
# pipeline saved with no usable sentiment (NULL / the literal "undefined"), and
# the Neutral + Low-importance ones: checked against Oct-Nov 2026 data, those
# are almost entirely stories the classifier judged not to be about the asset
# at all (other coins, general tech) that the feed filter let through.
# Also drops rows listed in Hidden_Signals (sql/002_hidden_signals.sql): kept
# in the database but not shown, e.g. off-topic Bitcoin rows from before the
# n8n relevance filter.
RELEVANT_SIGNAL_SQL = """
    Sentiment IN ('Bullish', 'Bearish', 'Mixed', 'Neutral', 'Positive', 'Negative')
    AND NOT (Sentiment = 'Neutral' AND Importance = 'Low')
    AND ID NOT IN (SELECT Signal_ID FROM dbo.Hidden_Signals)
"""

_SENTIMENT_ALIASES = {"Positive": "Bullish", "Negative": "Bearish"}


def normalize_sentiment(sentiment: Optional[str]) -> Optional[str]:
    """A few signals were saved as Positive/Negative instead of the usual
    Bullish/Bearish - same meaning, one vocabulary."""
    cleaned = (sentiment or "").strip()
    return _SENTIMENT_ALIASES.get(cleaned, cleaned) or None


# Fetch_Prices.py records a price every ~10 minutes, but only while the PC is
# on and the task is enabled. Across a hole in the price history the "nearest"
# price can be a day away, and comparing it would invent a move that never
# happened - so a price further than this from the moment we need is missing.
MAX_PRICE_GAP = datetime.timedelta(minutes=30)

# Benchmark prices filled in from hourly bars for the months before they were
# recorded live (tools/backfill_benchmark_history.py). Close enough for the
# day reading, too coarse for the first hour - see build_news_impact.
HOURLY_SOURCES = {"yahoo-1h-hist"}


def _measurement_plan(symbol: str, event_time: datetime.datetime):
    """When to take the "before" price and the 1h / 24h "after" prices.

    Returns (start, oldest_baseline, baseline_may_follow, targets): the
    baseline is the last price at/before `start` but no older than
    `oldest_baseline`; `baseline_may_follow` allows falling back to a price
    just after `start` when none was recorded shortly before it.
    """
    hour = datetime.timedelta(hours=1)

    if symbol not in SESSION_TRADED_ASSETS:
        return event_time, event_time - MAX_PRICE_GAP, True, {
            1: event_time + hour,
            24: event_time + 24 * hour,
        }

    if market_hours.is_open(event_time):
        start = event_time
        oldest_baseline = event_time - MAX_PRICE_GAP
        baseline_may_follow = True
    else:
        # News outside the session can only move the price at the next open.
        # Every price recorded since the last close is still that close, so
        # any of them is a valid "before" price - but one taken after the open
        # already contains the reaction we want to measure.
        start = market_hours.next_open(event_time)
        oldest_baseline = market_hours.previous_close(start)
        baseline_may_follow = False

    return start, oldest_baseline, baseline_may_follow, {
        1: start + hour,
        24: market_hours.same_time_next_trading_day(start),
    }


def _to_float(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_confidence(value) -> Optional[float]:
    """The AI's stated confidence, on its 0-1 scale. A few early rows (June
    2026, before the prompt fixed the format) hold 0, whole numbers like 4-6,
    or words like "High" - not a real probability. Those are treated as "no
    confidence given" instead of 0% or 400%, so they can't distort the
    confidence check."""
    number = _to_float(value)
    if number is None or not 0 < number <= 1:
        return None
    return number


def _pct_change(base: Optional[float], new: Optional[float]) -> Optional[float]:
    if base is None or new is None or base == 0:
        return None
    return round((new - base) / base * 100, 2)


def _clean_str(value: Optional[str]) -> str:
    """Strips a DB string field and discards it if it's empty or the literal
    string "undefined" - a known bad value from a handful of signals where
    the n8n workflow's variable interpolation failed (e.g. signal ID 1205)."""
    text = (value or "").strip()
    if not text or text.lower() == "undefined":
        return ""
    return text


def _derive_headline(article_title: Optional[str], summary: Optional[str]) -> str:
    """Older signals (generated before the n8n workflow started passing
    through Article_Title/Source_URL) have no article metadata at all, only
    an AI-written Summary. Use that as the headline instead of showing a
    meaningless 'Untitled article'."""
    title = _clean_str(article_title)
    if title:
        return title

    text = _clean_str(summary)
    if not text:
        return "Market signal"
    return text if len(text) <= 140 else text[:140].rstrip() + "…"


def _classify_outcome(
    symbol: str,
    sentiment: Optional[str],
    change_1h: Optional[float],
    change_24h: Optional[float],
    at: Optional[datetime.datetime] = None,
    raw: bool = False,
) -> str:
    # Prefer the 24h read once it exists - it's a steadier signal than 1h noise.
    if change_24h is not None:
        return _judge_move(sentiment, change_24h, _move_threshold(symbol, 24, at, raw))
    return _judge_move(sentiment, change_1h, _move_threshold(symbol, 1, at, raw))


def _judge_move(sentiment: Optional[str], change: Optional[float], threshold: float) -> str:
    if change is None:
        return "Too Early"

    normalized_sentiment = (sentiment or "").strip().lower()

    if abs(change) < threshold or normalized_sentiment in ("neutral", "mixed", ""):
        return "Inconclusive"

    moved_up = change > 0

    if normalized_sentiment == "bullish":
        return "Confirmed" if moved_up else "Against Call"
    if normalized_sentiment == "bearish":
        return "Confirmed" if not moved_up else "Against Call"

    return "Inconclusive"


CONFIDENCE_BUCKETS = [
    ("Low (<0.60)", lambda c: c is not None and c < 0.60),
    ("Medium (0.60-0.80)", lambda c: c is not None and 0.60 <= c < 0.80),
    ("High (0.80+)", lambda c: c is not None and c >= 0.80),
]


def _pct(numerator: int, denominator: int) -> Optional[float]:
    return round(numerator / denominator * 100, 1) if denominator else None


def _confidence_breakdown(entries: list[dict]) -> list[dict]:
    """Does the AI's own confidence score actually mean anything? Buckets
    every decisive call (Confirmed/Against Call) by its stated confidence
    and reports the real hit rate in each bucket - the only way to tell
    whether 'high confidence' calls are worth trusting more. Takes market
    moves (or anything with Confidence and Outcome)."""
    breakdown = []

    for label, matches_bucket in CONFIDENCE_BUCKETS:
        bucket_entries = [e for e in entries if matches_bucket(e["Confidence"])]
        decisive = [e for e in bucket_entries if e["Outcome"] in ("Confirmed", "Against Call")]
        confirmed = [e for e in decisive if e["Outcome"] == "Confirmed"]
        decisive_confidences = [e["Confidence"] for e in decisive if e["Confidence"] is not None]

        breakdown.append(
            {
                "Label": label,
                "Signal_Count": len(bucket_entries),
                "Decisive_Count": len(decisive),
                "Accuracy_Percent": _pct(len(confirmed), len(decisive)),
                # The bucket's real average stated confidence (not just its
                # boundary) - shown next to its real accuracy so a user can
                # compare "what the AI said" against "what actually happened".
                "Avg_Confidence_Percent": (
                    round(statistics.mean(decisive_confidences) * 100, 1) if decisive_confidences else None
                ),
            }
        )

    return breakdown


def _expected_calibration_error(breakdown: list[dict]) -> Optional[float]:
    """The standard Expected Calibration Error: the average gap between
    stated confidence and real accuracy, weighted by how many decisive
    calls sat in each confidence bucket - in percentage points, so e.g.
    12.0 means confidence is off by about 12 points on average."""
    usable = [
        b
        for b in breakdown
        if b["Decisive_Count"] > 0 and b["Avg_Confidence_Percent"] is not None and b["Accuracy_Percent"] is not None
    ]
    total = sum(b["Decisive_Count"] for b in usable)
    if not total:
        return None

    weighted_gap = sum(
        b["Decisive_Count"] * abs(b["Accuracy_Percent"] - b["Avg_Confidence_Percent"]) for b in usable
    )
    return round(weighted_gap / total, 1)


# Signals whose measurement starts within this span of the first one are
# judged against the same stretch of price action - one market move.
MARKET_MOVE_SPAN = datetime.timedelta(hours=1)


def _group_into_market_moves(entries: list[dict]) -> list[list[dict]]:
    """Several headlines often land on the same price move: a batch saved
    together, or a weekend's worth of NVDA news all measured from Monday's
    open. Counting each of them would let one move outweigh every other day,
    so they are grouped and the group is judged once."""
    resolved = sorted(
        (e for e in entries if e["Outcome"] in ("Confirmed", "Against Call", "Inconclusive")),
        key=lambda e: e["Measured_From"],
    )

    moves = []
    move_start = None
    for entry in resolved:
        start = datetime.datetime.fromisoformat(entry["Measured_From"])
        if move_start is None or start - move_start > MARKET_MOVE_SPAN:
            moves.append([])
            move_start = start
        moves[-1].append(entry)
    return moves


def _judge_market_move(symbol: str, move: list[dict]) -> dict:
    """The AI's prevailing call on this move (more Bullish or more Bearish
    headlines) against the typical price change measured over it."""
    bullish = [e for e in move if (e["Sentiment"] or "").lower() == "bullish"]
    bearish = [e for e in move if (e["Sentiment"] or "").lower() == "bearish"]
    if len(bullish) > len(bearish):
        call, side = "Bullish", bullish
    elif len(bearish) > len(bullish):
        call, side = "Bearish", bearish
    else:
        call, side = "Neutral", move

    confidences = [e["Confidence"] for e in side if e["Confidence"] is not None]
    confidence = statistics.mean(confidences) if confidences else None

    # Important news pointed both ways while the market was closed and all of
    # it landed on the same opening move (see _mark_mixed_closed_market_news).
    if any(e.get("Closed_Market_Mixed") for e in move):
        return {"Outcome": "Inconclusive", "Confidence": confidence, "Call": call}

    # A day-long read that later big news landed inside can't be credited to
    # this move (see _mark_later_news_overlap): judge on the clean first hour
    # instead, or call it Inconclusive when even that hour isn't clean.
    clean_day = [e for e in move if not e.get("Later_News_In_Day")]
    if clean_day:
        changes = [
            e["Change_24h_Percent"] if e["Change_24h_Percent"] is not None else e["Change_1h_Percent"]
            for e in clean_day
        ]
        horizon = 24
    else:
        changes = [e["Change_1h_Percent"] for e in move if not e.get("Later_News_In_Hour")]
        horizon = 1
    changes = [c for c in changes if c is not None]
    if not changes:
        return {"Outcome": "Inconclusive", "Confidence": confidence, "Call": call}

    return {
        "Call": call,
        # Blends 24h and 1h reads (per-entry fallback), but 24h is the common
        # case and the steadier one - judged against that horizon's threshold.
        # Each headline carries the bar that applied when it came out.
        "Outcome": _judge_move(
            call,
            statistics.median(changes),
            move[0].get(f"Threshold_{horizon}h_Percent") or _move_threshold(symbol, horizon),
        ),
        "Confidence": confidence,
    }


def _mark_later_news_overlap(symbol: str, entries: list[dict]) -> None:
    """Event-study "clean window" rule. If a High-importance headline pointing
    the other way, that clearly moved the price on its own, came out inside this headline's
    measurement window, the window's move is no longer this headline's alone:
      - later news inside the next trading day only -> judge on the first hour
      - later news inside the first hour too        -> Inconclusive
    E.g. a weekend headline measured from Monday 4:00 must not get credit or
    blame for Monday 8:55's "CEO reinstated" jump."""
    def hour_threshold(e):
        return e.get("Threshold_1h_Percent") or _move_threshold(symbol, 1)

    # Only news pointing the OTHER way counts: the same story re-reported by
    # another outlet minutes later (same direction) isn't a rival cause.
    movers = {"bullish": [], "bearish": []}
    for e in entries:
        direction = (e["Sentiment"] or "").lower()
        if (
            direction in movers
            and e["Importance"] == "High"
            and e["Change_1h_Percent"] is not None
            and abs(e["Change_1h_Percent"]) >= hour_threshold(e)
        ):
            movers[direction].append(datetime.datetime.fromisoformat(e["Measured_From"]))
    for times in movers.values():
        times.sort()
    opposite = {"bullish": "bearish", "bearish": "bullish"}

    for entry in entries:
        start = datetime.datetime.fromisoformat(entry["Measured_From"])
        day_end = entry.pop("_Day_Target")
        rivals = movers.get(opposite.get((entry["Sentiment"] or "").lower()), [])
        i = bisect.bisect_right(rivals, start)
        if i >= len(rivals) or rivals[i] > day_end:
            continue
        entry["Later_News_In_Day"] = True
        entry["Later_News_In_Hour"] = rivals[i] <= start + datetime.timedelta(hours=1)
        if entry["Outcome"] in ("Confirmed", "Against Call", "Inconclusive"):
            entry["Outcome"] = (
                "Inconclusive"
                if entry["Later_News_In_Hour"]
                else _judge_move(entry["Sentiment"], entry["Change_1h_Percent"], hour_threshold(entry))
            )


# News published at least this long before its measurement starts was waiting
# for a closed market to open (overnight, weekend, holiday).
DEFERRED_START_GAP = datetime.timedelta(minutes=15)


def _mark_mixed_closed_market_news(symbol: str, entries: list[dict]) -> None:
    """While NVDA's market is closed, every headline is measured from the same
    next opening, so they all share one price jump. If important news in that
    batch pointed BOTH ways, the jump can't be pinned on either side - e.g. a
    weekend of bad headlines followed by Monday's "CEO reinstated" got marked
    'Against Call' only because the good news won. Such batches are marked
    Inconclusive, with the reason, instead of being scored."""
    if symbol != "NVDA":
        return  # Bitcoin trades around the clock; nothing waits for an open.

    batches: dict[str, list[dict]] = {}
    for e in entries:
        start = datetime.datetime.fromisoformat(e["Measured_From"])
        published = datetime.datetime.fromisoformat(e["Event_Time"])
        if start - published >= DEFERRED_START_GAP:
            batches.setdefault(e["Measured_From"], []).append(e)

    for batch in batches.values():
        important = {(e["Sentiment"] or "").lower() for e in batch if e["Importance"] == "High"}
        if not {"bullish", "bearish"} <= important:
            continue
        for e in batch:
            e["Closed_Market_Mixed"] = True
            if e["Outcome"] in ("Confirmed", "Against Call"):
                e["Outcome"] = "Inconclusive"


def naive_baseline(moves: list[dict]) -> dict:
    """The AI against the simplest possible guess on the same clear moves:
    always calling the direction that turned out to be more common (always
    "up" or always "down", chosen with hindsight, which favours the guess).

    Fair comparison on the cases where the two disagree (the AI called the
    less common direction): the AI wins those it got right and loses those it
    got wrong. An exact binomial test against 50% at the 5% level decides
    whether the AI is clearly better, clearly worse, or neither; fewer than
    BASELINE_MIN_DECISIVE clear moves is too few to say."""
    decisive = [m for m in moves if m["Outcome"] in ("Confirmed", "Against Call") and m.get("Call") in ("Bullish", "Bearish")]
    went_up = 0
    for m in decisive:
        right = m["Outcome"] == "Confirmed"
        went_up += (m["Call"] == "Bullish") == right
    n = len(decisive)
    result = {"Decisive": n, "Went_Up": went_up, "Went_Down": n - went_up}
    if n == 0:
        result["Verdict"] = "too_few"
        return result
    guess = "up" if went_up >= n - went_up else "down"
    guess_call = "Bullish" if guess == "up" else "Bearish"
    guess_right = max(went_up, n - went_up)
    ai_right = sum(1 for m in decisive if m["Outcome"] == "Confirmed")
    differ = [m for m in decisive if m["Call"] != guess_call]
    wins = sum(1 for m in differ if m["Outcome"] == "Confirmed")
    losses = len(differ) - wins
    result.update({
        "Guess": guess,
        "Guess_Right": guess_right,
        "Guess_Accuracy_Percent": _pct(guess_right, n),
        "AI_Right": ai_right,
        "AI_Wins_When_Different": wins,
        "AI_Losses_When_Different": losses,
    })
    if n < BASELINE_MIN_DECISIVE:
        result["Verdict"] = "too_few"
    elif wins + losses and _binomial_upper(wins, wins + losses) < 0.05:
        result["Verdict"] = "better"
    elif wins + losses and _binomial_upper(losses, wins + losses) < 0.05:
        result["Verdict"] = "worse"
    else:
        result["Verdict"] = "not_clearly"
    return result


BASELINE_MIN_DECISIVE = 10


def _binomial_upper(k: int, n: int) -> float:
    """P(X >= k) for X ~ Binomial(n, 0.5)."""
    from math import comb
    return sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n


def compute_track_record(symbol: str) -> dict:
    """Aggregates outcomes across every signal on record for this asset -
    the honest, full-history version of 'was the AI actually right', not
    just a snapshot of the last few headlines. Each market move counts once,
    however many headlines were measured over it."""
    entries = build_news_impact(symbol, limit=100000)

    pending = Counter(e["Outcome"] for e in entries if e["Outcome"] in ("Too Early", "No Price Data"))
    moves = [_judge_market_move(symbol, move) for move in _group_into_market_moves(entries)]
    counts = Counter(move["Outcome"] for move in moves)

    resolved = len(moves)
    decisive = counts["Confirmed"] + counts["Against Call"]

    # The old per-headline figure, kept for comparison.
    signal_counts = Counter(e["Outcome"] for e in entries)
    signal_decisive = signal_counts["Confirmed"] + signal_counts["Against Call"]
    confidence_breakdown = _confidence_breakdown(moves)

    return {
        "Total_Signals": len(entries),
        "Market_Moves": resolved,
        "Decisive_Moves": decisive,
        "Confirmed": counts["Confirmed"],
        "Against_Call": counts["Against Call"],
        "Inconclusive": counts["Inconclusive"],
        "Too_Early": pending["Too Early"],
        "No_Price_Data": pending["No Price Data"],
        "Confirmed_Percent": _pct(counts["Confirmed"], resolved),
        "Against_Call_Percent": _pct(counts["Against Call"], resolved),
        "Inconclusive_Percent": _pct(counts["Inconclusive"], resolved),
        "Directional_Accuracy_Percent": _pct(counts["Confirmed"], decisive),
        "Signal_Directional_Accuracy_Percent": _pct(signal_counts["Confirmed"], signal_decisive),
        "Confidence_Breakdown": confidence_breakdown,
        "Calibration_Error_Percent": _expected_calibration_error(confidence_breakdown),
        "Baseline": naive_baseline(moves),
    }


# Every measured headline for an asset is rebuilt from the full price history,
# and a page load asks for it from several places at once (track record,
# highlights, news history, news types, stories...). Build it once per asset,
# share it for a minute, and make simultaneous callers wait for that one build.
NEWS_IMPACT_CACHE_SECONDS = 60
_ALL_SIGNALS = 100000
_impact_cache: dict[str, tuple[float, list[dict]]] = {}
_impact_locks: dict[str, threading.Lock] = {}
_impact_locks_guard = threading.Lock()


def build_news_impact(symbol: str, limit: int) -> list[dict]:
    """The `limit` most recent signals, newest first - including ones whose
    outcome isn't known yet, so fresh news is never hidden behind old
    headlines that happen to have a result. Measured over the full history
    (so overlap rules see every neighbour) and cached briefly."""
    with _impact_locks_guard:
        lock = _impact_locks.setdefault(symbol, threading.Lock())
    with lock:
        cached = _impact_cache.get(symbol)
        if cached is None or time.monotonic() - cached[0] > NEWS_IMPACT_CACHE_SECONDS:
            cached = (time.monotonic(), _compute_news_impact(symbol, _ALL_SIGNALS))
            _impact_cache[symbol] = cached
    return list(cached[1][:limit])


def _compute_news_impact(symbol: str, limit: int) -> list[dict]:
    signals = db.fetch_all_raw(
        """
        SELECT TOP (?) ID, Sentiment, Importance, Summary,
               Record_Time, Published_Time, Confidence, Analyst_Summary, Market_Narrative,
               Short_Term_View, Long_Term_View, Source_URL, Source_Name, Article_Title,
               News_Type, Story, Related_Company, Relation
        FROM dbo.Market_Signals
        WHERE Asset_Symbol = ?
          AND {filter}
        ORDER BY COALESCE(Published_Time, Record_Time) DESC
        """.format(filter=RELEVANT_SIGNAL_SQL),
        (limit, symbol),
    )

    if not signals:
        return []

    for signal in signals:
        signal["Sentiment"] = normalize_sentiment(signal["Sentiment"])

    prices = db.fetch_all_raw(
        """
        SELECT Price, Record_Time
        FROM dbo.Market_Prices
        WHERE Asset_Symbol = ?
        ORDER BY Record_Time ASC
        """,
        (symbol,),
    )

    price_times = [p["Record_Time"] for p in prices]
    price_values = [_to_float(p["Price"]) for p in prices]
    now = datetime.datetime.now()

    def make_lookups(times, values):
        def price_before_or_at(target_dt, oldest_allowed, may_follow):
            """Last recorded value at/just before target_dt - the honest
            'before the news broke' baseline. Optionally falls back to the
            nearest point either direction if nothing was recorded shortly
            before it."""
            idx = bisect.bisect_right(times, target_dt) - 1
            if idx >= 0 and times[idx] >= oldest_allowed:
                return values[idx]
            return nearest(target_dt) if may_follow else None

        def nearest(target_dt):
            if not times:
                return None
            idx = bisect.bisect_left(times, target_dt)
            candidates = [i for i in (idx - 1, idx) if 0 <= i < len(times)]
            if not candidates:
                return None
            best = min(candidates, key=lambda i: abs((times[i] - target_dt).total_seconds()))
            if abs(times[best] - target_dt) > MAX_PRICE_GAP:
                return None
            return values[best]

        return price_before_or_at, nearest

    price_before_or_at, nearest_price = make_lookups(price_times, price_values)

    benchmark_tickers = SECTOR_BENCHMARK.get(symbol, [])
    benchmark_symbol = "+".join(benchmark_tickers) if benchmark_tickers else None
    bench_lookups = []
    for ticker in benchmark_tickers:
        bench_rows = db.fetch_all_raw(
            """
            SELECT Value, Record_Time, Source
            FROM dbo.Macro_Indicators
            WHERE Indicator_Symbol = ?
            ORDER BY Record_Time ASC
            """,
            (ticker,),
        )
        # Two views of the same series: every point (for the day reading),
        # and only the precise ones (for the first hour - an hourly backfill
        # point can sit up to 30 minutes from the moment the hour needs).
        precise = [b for b in bench_rows if b["Source"] not in HOURLY_SOURCES]
        bench_lookups.append(
            (
                ticker,
                make_lookups(
                    [b["Record_Time"] for b in bench_rows],
                    [_to_float(b["Value"]) for b in bench_rows],
                ),
                make_lookups(
                    [b["Record_Time"] for b in precise],
                    [_to_float(b["Value"]) for b in precise],
                ),
            )
        )

    oldest_event = min(s["Published_Time"] or s["Record_Time"] for s in signals)
    volume_history = volume_reaction.VolumeHistory(
        symbol, volume_reaction.local_to_utc(oldest_event), symbol in SESSION_TRADED_ASSETS
    )

    # Pre-market / after-hours prices, for NVDA news outside the regular session.
    ext_series = ext_bench_series = None
    if symbol in SESSION_TRADED_ASSETS:
        ext_series = extended_hours.ExtendedSeries(symbol)
        ext_bench_series = extended_hours.ExtendedSeries(extended_hours.BENCHMARK_SYMBOL)
        if not ext_series.times or not ext_bench_series.times:
            ext_series = None

    # The whole market (QQQ, incl. pre-market / after-hours), for news about
    # Nvidia's neighbours: against chip stocks, a rival's or supplier's news
    # would cancel out, because those companies are part of the chip sector.
    market_series = None
    if symbol in SESSION_TRADED_ASSETS:
        market_series = extended_hours.ExtendedSeries(MARKET_SYMBOL)
        if not market_series.times:
            market_series = None

    def _regular_hours_measurement(event_time):
        """The original measurement: regular-session / round-the-clock
        prices from Market_Prices, benchmark from Macro_Indicators."""
        start, oldest_baseline, baseline_may_follow, targets = _measurement_plan(symbol, event_time)
        price_at_signal = price_before_or_at(start, oldest_baseline, baseline_may_follow)

        horizon_prices = {
            hours: nearest_price(target) if target <= now else None
            for hours, target in targets.items()
        }

        raw_change_1h = _pct_change(price_at_signal, horizon_prices.get(1))
        raw_change_24h = _pct_change(price_at_signal, horizon_prices.get(24))

        # Same before/+1h/+1day moments, but for the benchmark(s) - so we can
        # subtract out "the broader context moved" and isolate what this
        # headline actually did. When there's more than one benchmark (BTC),
        # average whichever have data at that moment - QQQ only trades market
        # hours, so an overnight/weekend BTC headline falls back to ETH
        # alone. Falls back to the raw move if nothing has data yet (history
        # only reaches back ~59 days).
        change_1h, change_24h = raw_change_1h, raw_change_24h
        bench_change_1h = bench_change_24h = None
        used = {1: [], 24: []}
        if bench_lookups:
            changes_1h, changes_24h = [], []
            for ticker, (day_before_or_at, day_nearest), (hour_before_or_at, hour_nearest) in bench_lookups:
                c1 = c24 = None
                if targets[1] <= now:
                    c1 = _pct_change(
                        hour_before_or_at(start, oldest_baseline, baseline_may_follow), hour_nearest(targets[1])
                    )
                if targets[24] <= now:
                    c24 = _pct_change(
                        day_before_or_at(start, oldest_baseline, baseline_may_follow), day_nearest(targets[24])
                    )
                if c1 is not None:
                    changes_1h.append(c1)
                    used[1].append(ticker)
                if c24 is not None:
                    changes_24h.append(c24)
                    used[24].append(ticker)

            if changes_1h:
                bench_change_1h = sum(changes_1h) / len(changes_1h)
            if changes_24h:
                bench_change_24h = sum(changes_24h) / len(changes_24h)
            if raw_change_1h is not None and bench_change_1h is not None:
                change_1h = round(raw_change_1h - bench_change_1h, 2)
            if raw_change_24h is not None and bench_change_24h is not None:
                change_24h = round(raw_change_24h - bench_change_24h, 2)

        return (
            start, targets, price_at_signal, horizon_prices, raw_change_1h, raw_change_24h,
            change_1h, change_24h, bench_change_1h, bench_change_24h, used,
        )

    entries = []

    for signal in signals:
        # Measure from when the news actually came out. A signal can be saved
        # hours after publication (feed delay, backlog of a new source), and by
        # then the market has already reacted. Older signals have no publish
        # time stored, so they fall back to when they were saved.
        event_time: datetime.datetime = signal["Published_Time"] or signal["Record_Time"]

        # NVDA news outside the regular session: measure with pre-market /
        # after-hours prices where we have them (see extended_hours.py).
        ext_plan = extended_hours.plan(ext_series, event_time) if ext_series else None
        if ext_plan:
            start, targets = ext_plan["start"], ext_plan["targets"]
            own = extended_hours.measure(ext_series, ext_plan, now)
            bench = extended_hours.measure(ext_bench_series, ext_plan, now)
            price_at_signal = own["before"]
            horizon_prices = {1: own[1], 24: own[24]}
            raw_change_1h = _pct_change(price_at_signal, own[1])
            raw_change_24h = _pct_change(price_at_signal, own[24])
            bench_change_1h = _pct_change(bench["before"], bench[1])
            bench_change_24h = _pct_change(bench["before"], bench[24])
            change_1h, change_24h = raw_change_1h, raw_change_24h
            if raw_change_1h is not None and bench_change_1h is not None:
                change_1h = round(raw_change_1h - bench_change_1h, 2)
            if raw_change_24h is not None and bench_change_24h is not None:
                change_24h = round(raw_change_24h - bench_change_24h, 2)
            entry_benchmark = extended_hours.BENCHMARK_SYMBOL
            measured_session = ext_plan["session"]
            used = {
                1: [entry_benchmark] if bench_change_1h is not None else [],
                24: [entry_benchmark] if bench_change_24h is not None else [],
            }
        else:
            (
                start, targets, price_at_signal, horizon_prices, raw_change_1h, raw_change_24h,
                change_1h, change_24h, bench_change_1h, bench_change_24h, used,
            ) = _regular_hours_measurement(event_time)
            entry_benchmark = benchmark_symbol
            measured_session = None

        market_change_1h = market_change_24h = None
        if market_series:
            market_plan = ext_plan or {
                "start": start,
                "targets": targets,
                "baseline_cutoff": start,
                "baseline_max_age": extended_hours.MAX_GAP,
            }
            market = extended_hours.measure(market_series, market_plan, now)
            market_change_1h = _pct_change(market["before"], market[1])
            market_change_24h = _pct_change(market["before"], market[24])

        threshold_1h = _move_threshold(symbol, 1, start)
        threshold_24h = _move_threshold(symbol, 24, start)
        outcome = _classify_outcome(symbol, signal["Sentiment"], change_1h, change_24h, start)
        if outcome == "Too Early" and targets[1] <= now:
            # The hour has passed - the move can't be judged because prices
            # weren't being recorded around the news, not because it's recent.
            outcome = "No Price Data"

        headline = _derive_headline(signal["Article_Title"], signal["Summary"])

        volume = (
            volume_history.reaction(start)
            if targets[1] <= now
            else {"Volume_Ratio": None, "Buy_Share_Percent": None}
        )

        entries.append(
            {
                "Signal_ID": signal["ID"],
                "Article_Title": headline,
                "Source_Name": _clean_str(signal["Source_Name"]) or "Source not recorded",
                "Source_URL": signal["Source_URL"],
                "Event_Time": event_time.isoformat(),
                "Measured_From": start.isoformat(),
                # The signal AI's own label (from 2026-12-08); the keyword guess
                # for older headlines.
                "Category": _clean_str(signal["News_Type"]) or classify_category(
                    headline, signal["Summary"], signal["Analyst_Summary"], signal["Market_Narrative"]
                ),
                "Category_Source": "ai" if _clean_str(signal["News_Type"]) else "keywords",
                "Story": _clean_str(signal["Story"]),
                "Related_Company": _clean_str(signal["Related_Company"]),
                "Relation": _clean_str(signal["Relation"]),
                "Sentiment": signal["Sentiment"],
                "Importance": signal["Importance"],
                "Confidence": _to_confidence(signal["Confidence"]),
                "Summary": signal["Summary"],
                "Analyst_Summary": signal["Analyst_Summary"],
                "Market_Narrative": signal["Market_Narrative"],
                "Short_Term_View": signal["Short_Term_View"],
                "Long_Term_View": signal["Long_Term_View"],
                "Price_At_Signal": price_at_signal,
                "Price_1h_After": horizon_prices.get(1),
                "Price_24h_After": horizon_prices.get(24),
                "Change_1h_Percent": change_1h,
                "Change_24h_Percent": change_24h,
                "Raw_Change_1h_Percent": raw_change_1h,
                "Raw_Change_24h_Percent": raw_change_24h,
                "Benchmark_Symbol": entry_benchmark if bench_change_1h is not None or bench_change_24h is not None else None,
                # "pre" / "post": measured in pre-market / after-hours trading from
                # the moment the news came out; "closed": nothing was trading, so
                # measured from the next pre-market start; None: regular method.
                "Measured_Session": measured_session,
                "_Day_Target": targets[24],
                # End of the "+1 day" window - lets lists tell when two
                # headlines' day readings cover the same stretch of prices.
                "Measured_Until": targets[24].isoformat(),
                # For "check it yourself": which benchmark(s) each reading
                # actually subtracted (BTC news at night has no QQQ price, so
                # only ETH), and how big a move had to be to count.
                "Benchmark_Used_1h": "+".join(used[1]) or None,
                "Benchmark_Used_24h": "+".join(used[24]) or None,
                "Threshold_1h_Percent": threshold_1h,
                "Threshold_24h_Percent": threshold_24h,
                # NVDA only: the whole market over the same window, and how much
                # more (or less) Nvidia moved than it - used for neighbour news.
                "Market_Change_1h_Percent": market_change_1h,
                "Market_Change_24h_Percent": market_change_24h,
                "Change_vs_Market_1h_Percent": (
                    round(raw_change_1h - market_change_1h, 2)
                    if raw_change_1h is not None and market_change_1h is not None else None
                ),
                "Change_vs_Market_24h_Percent": (
                    round(raw_change_24h - market_change_24h, 2)
                    if raw_change_24h is not None and market_change_24h is not None else None
                ),
                "Benchmark_Change_1h_Percent": bench_change_1h,
                "Benchmark_Change_24h_Percent": bench_change_24h,
                "Outcome": outcome,
                "Volume_Ratio": volume["Volume_Ratio"],
                "Volume_Level": volume_reaction.volume_level(volume["Volume_Ratio"]),
                "Buy_Share_Percent": volume["Buy_Share_Percent"],
            }
        )

    _mark_later_news_overlap(symbol, entries)
    _mark_mixed_closed_market_news(symbol, entries)

    return entries


# How far back "this week" looks, and how many headlines land in it - kept
# generous so a slow news week still returns something and a busy one still
# gets ranked, not truncated before ranking.
WEEKLY_HIGHLIGHTS_LOOKBACK_DAYS = 7
WEEKLY_HIGHLIGHTS_SOURCE_LIMIT = 150


_IMPORTANCE_RANK = {"High": 2, "Medium": 1, "Low": 0}


def _impact_score(entry: dict) -> Optional[tuple[float, datetime.datetime]]:
    """(size of the benchmark-adjusted move, end of the window it covers).
    The day reading when there is one, else the first hour for headlines too
    recent for a day reading. None when that reading could not be adjusted
    for the benchmark: the list promises "after benchmark adjustment", and a
    raw move would win the ranking just by riding a market-wide swing."""
    start = datetime.datetime.fromisoformat(entry["Measured_From"])
    if entry["Raw_Change_24h_Percent"] is not None:
        if entry.get("Benchmark_Change_24h_Percent") is None:
            return None
        return abs(entry["Change_24h_Percent"]), datetime.datetime.fromisoformat(entry["Measured_Until"])
    if entry["Raw_Change_1h_Percent"] is not None:
        if entry.get("Benchmark_Change_1h_Percent") is None:
            return None
        return abs(entry["Change_1h_Percent"]), start + datetime.timedelta(hours=1)
    return None


def pick_distinct_moves(entries: list[dict], top_n: int) -> list[dict]:
    """The top_n biggest moves, each a different stretch of prices.

    Headlines published a few hours apart have overlapping day windows, so
    one crash shows up as the "move" of every headline that came out the
    evening before it - the same fall listed three times. Going biggest
    first, a headline whose window overlaps one already picked is not a new
    move: it is counted on the picked one instead (Same_Move_Headlines).
    Ties (a batch measured from one moment) go to the more important, then
    the earlier headline."""
    scored = []
    for entry in entries:
        score = _impact_score(entry)
        if score is not None:
            scored.append((score[0], datetime.datetime.fromisoformat(entry["Measured_From"]), score[1], entry))
    scored.sort(key=lambda s: (-s[0], -_IMPORTANCE_RANK.get(s[3]["Importance"], 0), s[3]["Event_Time"]))

    picked: list[tuple[datetime.datetime, datetime.datetime, dict]] = []
    for _, start, end, entry in scored:
        overlap = next((p for p in picked if start < p[1] and p[0] < end), None)
        if overlap is not None:
            overlap[2]["Same_Move_Headlines"] += 1
            continue
        if len(picked) < top_n:
            picked.append((start, end, {**entry, "Same_Move_Headlines": 0}))
    return [p[2] for p in picked]


def build_weekly_highlights(symbol: str, days: int = WEEKLY_HIGHLIGHTS_LOOKBACK_DAYS, top_n: int = 5) -> list[dict]:
    """Which headlines actually moved price the most this week, after
    benchmark adjustment - the dashboard's core claim (that it reads news
    impact better than a generic chart) made concrete. Ranked by the 24h
    read, the steadier of the two measurements, falling back to 1h for
    headlines too recent to have a 24h read yet.

    Several headlines often cover one move (a batch saved together, a
    weekend's NVDA news all measured from Monday's open, or a crash that
    every headline of the evening before "catches" in its day window), so
    each entry is a distinct stretch of prices - see pick_distinct_moves."""
    entries = build_news_impact(symbol, limit=WEEKLY_HIGHLIGHTS_SOURCE_LIMIT)
    cutoff = datetime.datetime.now() - datetime.timedelta(days=days)
    recent = [e for e in entries if datetime.datetime.fromisoformat(e["Event_Time"]) >= cutoff]
    return pick_distinct_moves(recent, top_n)


def build_mood_impact(symbol: str, limit: int) -> list[dict]:
    """Mirrors build_news_impact's price/benchmark measurement, but for
    Market_Mood rows instead of Market_Signals - the overall mood snapshot's
    own Mood_Sentiment judged against what price actually did afterward,
    completely separate from the per-headline track record. Mood_Sentiment
    is a newer column (added once the Mood_Confidence-vs-signal-Confidence
    mismatch was found); rows recorded before it was added have it NULL and
    are skipped here rather than counted as an unclassified 'Inconclusive'."""
    moods = db.fetch_all_raw(
        """
        SELECT TOP (?) ID, Market_Mood, Mood_Sentiment, Confidence, Record_Time
        FROM dbo.Market_Mood
        WHERE Asset_Symbol = ? AND Mood_Sentiment IS NOT NULL
          AND Is_Excluded = 0 AND Market_Mood <> 'Parsing Failed'
        ORDER BY Record_Time DESC
        """,
        (limit, symbol),
    )

    if not moods:
        return []

    prices = db.fetch_all_raw(
        """
        SELECT Price, Record_Time
        FROM dbo.Market_Prices
        WHERE Asset_Symbol = ?
        ORDER BY Record_Time ASC
        """,
        (symbol,),
    )

    price_times = [p["Record_Time"] for p in prices]
    price_values = [_to_float(p["Price"]) for p in prices]
    now = datetime.datetime.now()

    def make_lookups(times, values):
        def price_before_or_at(target_dt, oldest_allowed, may_follow):
            idx = bisect.bisect_right(times, target_dt) - 1
            if idx >= 0 and times[idx] >= oldest_allowed:
                return values[idx]
            return nearest(target_dt) if may_follow else None

        def nearest(target_dt):
            if not times:
                return None
            idx = bisect.bisect_left(times, target_dt)
            candidates = [i for i in (idx - 1, idx) if 0 <= i < len(times)]
            if not candidates:
                return None
            best = min(candidates, key=lambda i: abs((times[i] - target_dt).total_seconds()))
            if abs(times[best] - target_dt) > MAX_PRICE_GAP:
                return None
            return values[best]

        return price_before_or_at, nearest

    price_before_or_at, nearest_price = make_lookups(price_times, price_values)

    benchmark_tickers = SECTOR_BENCHMARK.get(symbol, [])
    benchmark_symbol = "+".join(benchmark_tickers) if benchmark_tickers else None
    bench_lookups = []
    for ticker in benchmark_tickers:
        bench_rows = db.fetch_all_raw(
            """
            SELECT Value, Record_Time
            FROM dbo.Macro_Indicators
            WHERE Indicator_Symbol = ?
            ORDER BY Record_Time ASC
            """,
            (ticker,),
        )
        bench_lookups.append(
            make_lookups(
                [b["Record_Time"] for b in bench_rows],
                [_to_float(b["Value"]) for b in bench_rows],
            )
        )

    # Pre-market / after-hours prices (NVDA only), like the news: a
    # mood written at 18:00 or on a Saturday is measured from its own moment
    # or the next pre-market start, not lumped into the 9:30 opening jump.
    ext_series = ext_bench_series = None
    if symbol in SESSION_TRADED_ASSETS:
        ext_series = extended_hours.ExtendedSeries(symbol)
        ext_bench_series = extended_hours.ExtendedSeries(extended_hours.BENCHMARK_SYMBOL)
        if not ext_series.times or not ext_bench_series.times:
            ext_series = None

    entries = []

    for mood in moods:
        event_time: datetime.datetime = mood["Record_Time"]
        ext_plan = extended_hours.plan(ext_series, event_time) if ext_series else None
        if ext_plan:
            start, targets = ext_plan["start"], ext_plan["targets"]
            own = extended_hours.measure(ext_series, ext_plan, now)
            price_at_signal = own["before"]
            horizon_prices = {1: own[1], 24: own[24]}
            change_1h = _pct_change(price_at_signal, own[1])
            change_24h = _pct_change(price_at_signal, own[24])
            outcome = _classify_outcome(symbol, mood["Mood_Sentiment"], change_1h, change_24h, start, raw=True)
            if outcome == "Too Early" and targets[1] <= now:
                outcome = "No Price Data"
            entries.append(
                {
                    "Mood_ID": mood["ID"],
                    "Market_Mood": mood["Market_Mood"],
                    "Event_Time": event_time.isoformat(),
                    "Measured_From": start.isoformat(),
                    "Measured_Session": ext_plan["session"],
                    "Sentiment": mood["Mood_Sentiment"],
                    "Confidence": _to_confidence(mood["Confidence"]),
                    "Price_At_Signal": price_at_signal,
                    "Price_1h_After": horizon_prices.get(1),
                    "Price_24h_After": horizon_prices.get(24),
                    "Change_1h_Percent": change_1h,
                    "Change_24h_Percent": change_24h,
                    "Outcome": outcome,
                }
            )
            continue

        start, oldest_baseline, baseline_may_follow, targets = _measurement_plan(symbol, event_time)
        price_at_signal = price_before_or_at(start, oldest_baseline, baseline_may_follow)

        horizon_prices = {
            hours: nearest_price(target) if target <= now else None
            for hours, target in targets.items()
        }

        raw_change_1h = _pct_change(price_at_signal, horizon_prices.get(1))
        raw_change_24h = _pct_change(price_at_signal, horizon_prices.get(24))

        # A mood is a forecast about the price itself ("which way from here?"),
        # so it is judged on the real price move - not benchmark-adjusted like
        # a single headline, where the goal is to isolate that one story.
        change_1h, change_24h = raw_change_1h, raw_change_24h

        outcome = _classify_outcome(symbol, mood["Mood_Sentiment"], change_1h, change_24h, start, raw=True)
        if outcome == "Too Early" and targets[1] <= now:
            outcome = "No Price Data"

        entries.append(
            {
                "Mood_ID": mood["ID"],
                "Market_Mood": mood["Market_Mood"],
                "Event_Time": event_time.isoformat(),
                "Measured_From": start.isoformat(),
                "Measured_Session": None,
                "Sentiment": mood["Mood_Sentiment"],
                "Confidence": _to_confidence(mood["Confidence"]),
                "Price_At_Signal": price_at_signal,
                "Price_1h_After": horizon_prices.get(1),
                "Price_24h_After": horizon_prices.get(24),
                "Change_1h_Percent": change_1h,
                "Change_24h_Percent": change_24h,
                "Outcome": outcome,
            }
        )

    return entries


# Moods are written every hour; consecutive ones with the same call overlap
# almost entirely (each looks a day ahead). Counting each separately let one
# price swing count 5 times. A run of same-direction moods whose start lies
# within this span of the run's first one is one forecast.
MOOD_FORECAST_SPAN = datetime.timedelta(hours=24)


def _group_mood_forecasts(entries: list[dict]) -> list[list[dict]]:
    resolved = sorted(
        (e for e in entries if e["Outcome"] in ("Confirmed", "Against Call", "Inconclusive")),
        key=lambda e: e["Measured_From"],
    )
    runs = []
    run_start = run_call = None
    for entry in resolved:
        start = datetime.datetime.fromisoformat(entry["Measured_From"])
        call = (entry["Sentiment"] or "").lower()
        if run_start is None or call != run_call or start - run_start > MOOD_FORECAST_SPAN:
            runs.append([])
            run_start, run_call = start, call
        runs[-1].append(entry)
    return runs


def compute_mood_track_record(symbol: str) -> dict:
    """Same aggregation as compute_track_record, but for the overall market
    mood snapshot's own Mood_Sentiment + Mood_Confidence rather than
    per-headline signals - so the Confidence number shown at the top of the
    dashboard finally has its own, correctly-matched accuracy history
    instead of borrowing (or going without) one."""
    with _impact_locks_guard:
        lock = _impact_locks.setdefault("mood:" + symbol, threading.Lock())
    with lock:
        cached = _impact_cache.get("mood:" + symbol)
        if cached is None or time.monotonic() - cached[0] > NEWS_IMPACT_CACHE_SECONDS:
            cached = (time.monotonic(), build_mood_impact(symbol, limit=_ALL_SIGNALS))
            _impact_cache["mood:" + symbol] = cached
    entries = cached[1]

    pending = Counter(e["Outcome"] for e in entries if e["Outcome"] in ("Too Early", "No Price Data"))
    moves = [_judge_market_move(symbol, move) for move in _group_mood_forecasts(entries)]
    counts = Counter(move["Outcome"] for move in moves)

    resolved = len(moves)
    decisive = counts["Confirmed"] + counts["Against Call"]
    confidence_breakdown = _confidence_breakdown(moves)

    return {
        "Total_Signals": len(entries),
        "Market_Moves": resolved,
        "Decisive_Moves": decisive,
        "Confirmed": counts["Confirmed"],
        "Against_Call": counts["Against Call"],
        "Inconclusive": counts["Inconclusive"],
        "Too_Early": pending["Too Early"],
        "No_Price_Data": pending["No Price Data"],
        "Confirmed_Percent": _pct(counts["Confirmed"], resolved),
        "Against_Call_Percent": _pct(counts["Against Call"], resolved),
        "Inconclusive_Percent": _pct(counts["Inconclusive"], resolved),
        "Directional_Accuracy_Percent": _pct(counts["Confirmed"], decisive),
        "Confidence_Breakdown": confidence_breakdown,
        "Calibration_Error_Percent": _expected_calibration_error(confidence_breakdown),
    }


def refresh_caches(symbols=("BTC", "NVDA")) -> None:
    """Rebuild the shared headline and mood measurements ahead of time, so a
    visitor almost never waits for the heavy first build."""
    for symbol in symbols:
        fresh = (time.monotonic(), _compute_news_impact(symbol, _ALL_SIGNALS))
        with _impact_locks_guard:
            lock = _impact_locks.setdefault(symbol, threading.Lock())
        with lock:
            _impact_cache[symbol] = fresh
        mood = (time.monotonic(), build_mood_impact(symbol, limit=_ALL_SIGNALS))
        with _impact_locks_guard:
            lock = _impact_locks.setdefault("mood:" + symbol, threading.Lock())
        with lock:
            _impact_cache["mood:" + symbol] = mood
