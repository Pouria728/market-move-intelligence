"""Nvidia's neighbours: news about its customers, suppliers and rivals, and
what Nvidia's own price did afterwards - measured against the whole market.

Why the whole market (QQQ) and not chip stocks: the rivals and suppliers are
themselves chip stocks, so a chip-sector yardstick would cancel out the very
spillover being looked for. Nvidia's move minus the market's move over the
same window (impact: Change_vs_Market_*) is "how much more than stocks in
general Nvidia moved after this news".

Which headlines count:
  - from 2026-12-08 the signal AI names the other company and its relation
    (Market_Signals.Related_Company / Relation);
  - older headlines have no such label, so a fixed list of Nvidia's best-known
    neighbours is matched against the headline - only when the headline does
    not name Nvidia itself (then it is Nvidia news, not neighbour news).

"Clearly moved" uses the same ~95% bar as the rest of the dashboard, set from
Nvidia's own news-day moves against the market (1.96 robust standard
deviations, so a few extreme days don't raise the bar for everything else).
Headlines landing on the same move count once.
"""

import datetime
import re
import statistics
import threading
from typing import Optional

from . import impact
from .news_types import SIGNIFICANCE, _binomial_tail

CACHE_FOR = datetime.timedelta(minutes=10)
RECENT_DAYS = 7
MIN_MOVES = 8
SAME_MOVE_SPAN = datetime.timedelta(hours=1)

# Nvidia's best-known neighbours and how they relate to it. Order matters only
# for headlines naming several: the first match wins.
KNOWN = [
    ("TSMC", "Supplier", r"\btsmc\b|taiwan semiconductor"),
    ("SK Hynix", "Supplier", r"\bsk hynix\b|\bhynix\b"),
    ("Micron", "Supplier", r"\bmicron\b"),
    ("Samsung", "Supplier", r"\bsamsung\b"),
    ("Foxconn", "Supplier", r"\bfoxconn\b|\bhon hai\b"),
    ("AMD", "Competitor", r"\bamd\b|advanced micro devices"),
    ("Intel", "Competitor", r"\bintel\b"),
    ("Broadcom", "Competitor", r"\bbroadcom\b"),
    ("Huawei", "Competitor", r"\bhuawei\b"),
    ("Qualcomm", "Competitor", r"\bqualcomm\b"),
    ("Microsoft", "Customer", r"\bmicrosoft\b|\bazure\b"),
    ("Alphabet", "Customer", r"\bgoogle\b|\balphabet\b"),
    ("Amazon", "Customer", r"\bamazon\b|\baws\b"),
    ("Meta", "Customer", r"\bmeta\b"),
    ("Oracle", "Customer", r"\boracle\b"),
    ("OpenAI", "Customer", r"\bopenai\b|\bstargate\b"),
    ("xAI", "Customer", r"\bxai\b"),
    ("CoreWeave", "Customer", r"\bcoreweave\b"),
    ("Super Micro", "Partner", r"\bsuper ?micro\b|\bsmci\b"),
    ("Dell", "Partner", r"\bdell\b"),
]
_KNOWN = [(name, relation, re.compile(pattern, re.I)) for name, relation, pattern in KNOWN]
_NVIDIA = re.compile(r"\bnvidia\b|\bnvda\b|jensen huang", re.I)
RELATION_ORDER = ["Customer", "Supplier", "Competitor", "Partner", "Other"]

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


def _neighbour(entry: dict) -> Optional[tuple[str, str, str]]:
    """(company, relation, how it was found) or None."""
    if entry.get("Related_Company"):
        return entry["Related_Company"], entry.get("Relation") or "Other", "ai"
    title = entry.get("Article_Title") or ""
    if _NVIDIA.search(title):
        return None
    for name, relation, pattern in _KNOWN:
        if pattern.search(title):
            return name, relation, "keywords"
    return None


def _moves(entries: list[dict]) -> list[float]:
    entries = sorted(entries, key=lambda e: e["Measured_From"])
    groups, start = [], None
    for e in entries:
        t = datetime.datetime.fromisoformat(e["Measured_From"])
        if start is None or t - start > SAME_MOVE_SPAN:
            groups.append([])
            start = t
        groups[-1].append(e["Change_vs_Market_24h_Percent"])
    return [statistics.median(g) for g in groups]


def _compute() -> dict:
    entries = impact.build_news_impact("NVDA", limit=100000)
    measured = [
        e for e in entries
        if e.get("Change_vs_Market_24h_Percent") is not None
        and not e.get("Later_News_In_Day") and not e.get("Closed_Market_Mixed")
    ]
    all_moves = _moves(measured)
    # Robust spread (median absolute deviation, scaled to match a standard
    # deviation): a few huge days - like the CEO's reinstatement - would
    # otherwise inflate the bar until nothing ever clears it.
    threshold = None
    if len(all_moves) > 10:
        centre = statistics.median(all_moves)
        robust_sd = 1.4826 * statistics.median(abs(m - centre) for m in all_moves)
        threshold = round(1.96 * robust_sd, 2)

    all_clear = sum(1 for m in all_moves if threshold and abs(m) >= threshold)
    all_rate = all_clear / len(all_moves) if all_moves else None

    neighbour_entries = []
    for e in entries:
        found = _neighbour(e)
        if found:
            neighbour_entries.append({**e, "Neighbour": found[0], "Neighbour_Relation": found[1], "Neighbour_Source": found[2]})

    by_relation = []
    for relation in RELATION_ORDER:
        rows = [
            e for e in neighbour_entries
            if e["Neighbour_Relation"] == relation
            and e.get("Change_vs_Market_24h_Percent") is not None
            and not e.get("Later_News_In_Day") and not e.get("Closed_Market_Mixed")
        ]
        if not rows:
            continue
        moves = _moves(rows)
        clear = sum(1 for m in moves if threshold and abs(m) >= threshold)
        # Compared with how often ANY Nvidia news cleared the bar (exact
        # binomial test, 5%) - with few moves nothing is called.
        standout = None
        if len(moves) >= MIN_MOVES and all_rate:
            if clear / len(moves) > all_rate and _binomial_tail(clear, len(moves), all_rate, True) < SIGNIFICANCE:
                standout = "more"
            elif clear / len(moves) < all_rate and _binomial_tail(clear, len(moves), all_rate, False) < SIGNIFICANCE:
                standout = "less"
        by_relation.append({
            "Relation": relation,
            "Headlines": len(rows),
            "Moves": len(moves),
            "Enough": len(moves) >= MIN_MOVES,
            "Typical_Move_Percent": round(statistics.median(abs(m) for m in moves), 2),
            "Clear_Moves": clear,
            "Clear_Move_Percent": round(clear / len(moves) * 100),
            "Standout": standout,
            "Companies": sorted({e["Neighbour"] for e in rows}),
        })

    cutoff = datetime.datetime.now() - datetime.timedelta(days=RECENT_DAYS)
    recent = [
        {
            "Signal_ID": e["Signal_ID"],
            "Company": e["Neighbour"],
            "Relation": e["Neighbour_Relation"],
            "Found_By": e["Neighbour_Source"],
            "Title": e["Article_Title"],
            "Source_URL": e["Source_URL"],
            "Event_Time": e["Event_Time"],
            "Sentiment": e["Sentiment"],
            "Importance": e["Importance"],
            "Change_vs_Market_1h_Percent": e.get("Change_vs_Market_1h_Percent"),
            "Change_vs_Market_24h_Percent": e.get("Change_vs_Market_24h_Percent"),
        }
        for e in neighbour_entries
        if datetime.datetime.fromisoformat(e["Event_Time"]) >= cutoff and e["Importance"] in ("High", "Medium")
    ]

    return {
        "Asset_Symbol": "NVDA",
        "Available": True,
        "Threshold_Percent": threshold,
        "Min_Moves": MIN_MOVES,
        "All_News_Moves": len(all_moves),
        "All_News_Clear_Percent": round(all_clear / len(all_moves) * 100) if all_moves else None,
        "All_News_Typical_Percent": round(statistics.median(abs(m) for m in all_moves), 2) if all_moves else None,
        "By_Relation": by_relation,
        "Recent": recent[:12],
        "Recent_Days": RECENT_DAYS,
    }


def build_neighbours(symbol: str) -> dict:
    if symbol != "NVDA":
        return {"Asset_Symbol": symbol, "Available": False, "Reason": "nvda_only"}
    now = datetime.datetime.now()
    with _lock:
        cached = _cache.get(symbol)
        if cached and now - cached[0] < CACHE_FOR:
            return cached[1]
    result = _compute()
    with _lock:
        _cache[symbol] = (now, result)
    return result
