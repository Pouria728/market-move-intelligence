"""Which kinds of news have really moved this asset - measured, not assumed.

For every kind of headline (impact.CATEGORY_RULES) this reports how far the
asset moved over the next trading day *beyond its peers* (the same
benchmark-adjusted 24h move used everywhere else: NVDA vs chip stocks, BTC vs
ETH + QQQ), and how often that move was big enough to count as a real
reaction rather than an ordinary day's wiggle (impact._move_threshold, ~95%
of normal noise).

Done the way an event study would:
  - only clean windows: headlines whose day had bigger opposite news inside it
    (Later_News_In_Day) or that shared a closed-market opening with news
    pointing both ways (Closed_Market_Mixed) are left out;
  - one count per price move: several headlines of the same kind landing on
    the same move (a batch, a weekend measured from Monday's open) count
    once, at their median move, so one busy day can't outweigh the rest;
  - a kind only "stands out" when an exact binomial test says its share of
    real moves differs from news in general at the 5% level - with small
    samples nothing does, and the page says so instead of crowning noise.
"""

import datetime
import math
import statistics
import threading
from collections import Counter, defaultdict
from typing import Optional

from . import db, impact

CACHE_FOR = datetime.timedelta(minutes=10)
# Fewer separate price moves than this and a kind is shown as "too few to say".
MIN_MOVES = 12
SIGNIFICANCE = 0.05
SAME_MOVE_SPAN = datetime.timedelta(hours=1)
BENCHMARK_LABEL = {"NVDA": "chip stocks", "BTC": "Ethereum and tech stocks"}

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


def _binomial_tail(k: int, n: int, p: float, upper: bool) -> float:
    """P(X >= k) if upper else P(X <= k), X ~ Binomial(n, p)."""
    ks = range(k, n + 1) if upper else range(0, k + 1)
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in ks)


def _moves(entries: list[dict]) -> list[dict]:
    """Groups headlines that landed on the same price move; one row per move."""
    entries = sorted(entries, key=lambda e: e["Measured_From"])
    groups: list[list[dict]] = []
    start = None
    for e in entries:
        t = datetime.datetime.fromisoformat(e["Measured_From"])
        if start is None or t - start > SAME_MOVE_SPAN:
            groups.append([])
            start = t
        groups[-1].append(e)
    moves = []
    for group in groups:
        lead = max(group, key=lambda e: abs(e["Change_24h_Percent"]))
        moves.append(
            {
                "Change": statistics.median(e["Change_24h_Percent"] for e in group),
                "Lead": lead,
                # The bar that applied when this move happened (it follows
                # calm and turbulent spells - see noise.py).
                "Threshold": group[0].get("Threshold_24h_Percent"),
            }
        )
    return moves


def _compute(symbol: str) -> dict:
    threshold = impact._move_threshold(symbol, 24, datetime.datetime.now())
    clean = [
        e
        for e in impact.build_news_impact(symbol, limit=100000)
        if e["Change_24h_Percent"] is not None
        and not e.get("Later_News_In_Day")
        and not e.get("Closed_Market_Mixed")
    ]
    by_kind: dict[str, list[dict]] = defaultdict(list)
    for e in clean:
        by_kind[e["Category"]].append(e)

    kinds = []
    all_moves = []
    for kind, entries in by_kind.items():
        moves = _moves(entries)
        all_moves.extend(moves)
        kinds.append({"Category": kind, "Headlines": len(entries), "_moves": moves})

    total = len(all_moves)
    overall_clear = sum(1 for m in all_moves if abs(m["Change"]) >= (m["Threshold"] or threshold))
    overall_rate = overall_clear / total if total else None

    rows = []
    for k in kinds:
        moves = k.pop("_moves")
        n = len(moves)
        clear = [m for m in moves if abs(m["Change"]) >= (m["Threshold"] or threshold)]
        standout = None
        if n >= MIN_MOVES and overall_rate:
            if len(clear) / n > overall_rate and _binomial_tail(len(clear), n, overall_rate, True) < SIGNIFICANCE:
                standout = "more"
            elif len(clear) / n < overall_rate and _binomial_tail(len(clear), n, overall_rate, False) < SIGNIFICANCE:
                standout = "less"
        biggest = max(moves, key=lambda m: abs(m["Change"]))
        lead = biggest["Lead"]
        rows.append(
            {
                **k,
                "Moves": n,
                "Enough": n >= MIN_MOVES,
                "Typical_Move_Percent": round(statistics.median(abs(m["Change"]) for m in moves), 2),
                "Clear_Moves": len(clear),
                "Clear_Move_Percent": round(len(clear) / n * 100),
                "Standout": standout,
                "Biggest": {
                    "Signal_ID": lead["Signal_ID"],
                    "Title": lead["Article_Title"],
                    "Event_Time": lead["Event_Time"],
                    "Change_24h_Percent": round(biggest["Change"], 2),
                },
            }
        )
    rows.sort(key=lambda r: (not r["Enough"], -r["Moves"]))

    return {
        "Asset_Symbol": symbol,
        "Benchmark": BENCHMARK_LABEL.get(symbol, "its benchmark"),
        "Threshold_Percent": round(threshold, 2),
        "Min_Moves": MIN_MOVES,
        "Moves": total,
        "Clear_Moves": overall_clear,
        "Clear_Move_Percent": round(overall_rate * 100) if overall_rate is not None else None,
        "Typical_Move_Percent": round(statistics.median(abs(m["Change"]) for m in all_moves), 2) if all_moves else None,
        "Kinds": rows,
    }


def build_news_types(symbol: str) -> dict:
    now = datetime.datetime.now()
    with _lock:
        cached = _cache.get(symbol)
        if cached and now - cached[0] < CACHE_FOR:
            return cached[1]
    result = _compute(symbol)
    with _lock:
        _cache[symbol] = (now, result)
    return result


def kind_row(symbol: str, category: str) -> Optional[dict]:
    """The measured history of one kind of news (used by the asset page)."""
    return next((k for k in build_news_types(symbol)["Kinds"] if k["Category"] == category), None)


TODAY_WINDOW = datetime.timedelta(hours=24)
MIN_TODAY_HEADLINES = 3
CATCH_ALL = "Market Structure"  # impact.classify_category's "none of the above"


def build_today_check(symbol: str) -> dict:
    """What today's important headlines are mostly about, and what that kind
    of news has really done to the price before - the story of the day
    checked against the measured record instead of taken on faith."""
    rows = db.fetch_all_raw(
        """
        SELECT Article_Title, Summary, Analyst_Summary, Market_Narrative
        FROM dbo.Market_Signals
        WHERE Asset_Symbol = ?
          AND Importance IN ('High', 'Medium')
          AND COALESCE(Published_Time, Record_Time) >= ?
          AND {filter}
        """.format(filter=impact.RELEVANT_SIGNAL_SQL),
        (symbol, datetime.datetime.now() - TODAY_WINDOW),  # Market_Signals times are local
    )
    kinds = Counter(
        impact.classify_category(
            impact._derive_headline(r["Article_Title"], r["Summary"]),
            r["Summary"], r["Analyst_Summary"], r["Market_Narrative"],
        )
        for r in rows
    )
    # Prefer a specific kind over the catch-all when it has enough headlines.
    ranked = [k for k, n in kinds.most_common() if n >= MIN_TODAY_HEADLINES]
    specific = [k for k in ranked if k != CATCH_ALL]
    kind = specific[0] if specific else (ranked[0] if ranked else None)
    if kind is None:
        return {"Asset_Symbol": symbol, "Available": False, "Reason": "few_headlines", "Today_Total": len(rows)}

    history = build_news_types(symbol)
    return {
        "Asset_Symbol": symbol,
        "Available": True,
        "Category": kind,
        "Today_Count": kinds[kind],
        "Today_Total": len(rows),
        "Benchmark": history["Benchmark"],
        "Overall_Clear_Percent": history["Clear_Move_Percent"],
        "History": kind_row(symbol, kind),
    }
