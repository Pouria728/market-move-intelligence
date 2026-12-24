"""What happened to the things we said to watch.

Every AI summary lists a few things to watch ("Government inflation data -
good sign: softer price pressures; bad sign: hotter numbers"). From
2026-12-23 each new summary also reports, for the previous summary's items,
whether a headline it just read shows the good sign, the bad sign, a mix,
or no news yet - naming that headline (Market_Mood.Watch_Followups_JSON).

This module turns that into something a reader can trust:
  - the named headline must really exist among the asset's headlines of
    the 48 hours the summary read; if it doesn't, the follow-up is dropped
    (an AI-invented "evidence" title is never shown);
  - when the item was first raised is taken from the summaries themselves;
  - the price move from then until the headline, and until now, is
    measured, not written by the AI.
Plain word matching was tried first and linked too many wrong headlines
(e.g. "US Dollar Index near 106" -> a Bitcoin support-level story), which is
why the AI - which reads the headlines anyway - names the evidence and the
code only checks it.
"""

import datetime
import json
import re
import threading
import time
from typing import Optional

from . import db, impact

LOOKBACK = datetime.timedelta(days=14)
EVIDENCE_WINDOW = datetime.timedelta(hours=48)
SAME_ITEM = 0.5          # word overlap for "same watch item, reworded"
SAME_TITLE = 0.8         # word overlap for "same headline" when not copied exactly
MAX_ITEMS = 4
CACHE_SECONDS = 300
OUTCOMES = {"good_sign", "bad_sign", "mixed"}

_cache: dict = {}
_lock = threading.Lock()
_WORD = re.compile(r"[a-z0-9$]+")


def _words(text: str) -> set:
    return set(_WORD.findall((text or "").lower()))


_SIGN_NOTE = re.compile(r"\((?:good|bad) sign:[^)]*\)?", re.IGNORECASE)


def _item_words(item: str) -> set:
    """Words of a watch item without its "(good sign: ...; bad sign: ...)"
    note, so a short and a long wording of one item count as the same."""
    return _words(_SIGN_NOTE.sub(" ", item or ""))


def _overlap(a: set, b: set) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def find_headline(title: str, headlines: list[dict]) -> Optional[dict]:
    """The real headline the AI named: an exact title, or one with nearly
    all the same words (it sometimes drops a quote mark or an ending)."""
    wanted = (title or "").strip().lower()
    if not wanted:
        return None
    for h in headlines:
        if (h["Article_Title"] or "").strip().lower() == wanted:
            return h
    wanted_words = _words(title)
    best = max(headlines, key=lambda h: _overlap(wanted_words, _words(h["Article_Title"])), default=None)
    if best is not None and _overlap(wanted_words, _words(best["Article_Title"])) >= SAME_TITLE:
        return best
    return None


def first_raised(item: str, moods: list[dict], before: datetime.datetime) -> Optional[datetime.datetime]:
    """When this watch item (or a rewording of it) first appeared, going
    back through the unbroken run of summaries that kept it."""
    words = _item_words(item)
    earliest = None
    for mood in sorted(moods, key=lambda m: m["Record_Time"], reverse=True):
        if mood["Record_Time"] >= before:
            continue
        try:
            items = json.loads(mood.get("Watch_Items_JSON") or "[]")
        except ValueError:
            items = []
        if any(_overlap(words, _item_words(i.get("item", ""))) >= SAME_ITEM for i in items if isinstance(i, dict)):
            earliest = mood["Record_Time"]
        elif earliest is not None:
            break
    return earliest


def _price_at(symbol: str, moment: datetime.datetime) -> Optional[float]:
    row = db.fetch_one(
        "SELECT TOP 1 Price FROM dbo.Market_Prices WHERE Asset_Symbol = ? AND Record_Time <= ? ORDER BY Record_Time DESC",
        (symbol, moment),
    )
    return float(row["Price"]) if row and row.get("Price") is not None else None


def _change(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return round((b - a) / a * 100, 2) if a and b else None


def pick_verdicts(moods: list[dict], headlines: list[dict]):
    """Pick the verdict to show for each watched item.

    Newest summaries win, but only among real verdicts: a later "no news yet"
    must not wipe out an earlier verdict that rests on a real headline (the
    AI only reads the last 48 hours, so it forgets older evidence). An item
    counts as still waiting only if no summary ever resolved it.
    Returns (verdicts, waiting, dropped); each verdict is
    (mood, followup, item, evidence_headline)."""
    verdicts = []
    resolved_words: list[set] = []
    pending_words: list[set] = []
    dropped = 0
    for mood in sorted(moods, key=lambda m: m["Record_Time"], reverse=True):
        try:
            followups = json.loads(mood.get("Watch_Followups_JSON") or "[]")
        except ValueError:
            continue
        for f in followups if isinstance(followups, list) else []:
            item = (f.get("item") or "").strip() if isinstance(f, dict) else ""
            if not item:
                continue
            words = _item_words(item)
            if any(_overlap(words, s) >= SAME_ITEM for s in resolved_words):
                continue
            if f.get("outcome") not in OUTCOMES:
                if not any(_overlap(words, s) >= SAME_ITEM for s in pending_words):
                    pending_words.append(words)
                continue
            window = [
                h for h in headlines
                if mood["Record_Time"] - EVIDENCE_WINDOW <= h["Published_Time"] <= mood["Record_Time"]
            ]
            evidence = find_headline(f.get("evidence", ""), window)
            if evidence is None:
                dropped += 1   # the AI named a headline we don't have - don't show it
                continue
            raised = first_raised(item, moods, mood["Record_Time"])
            if raised is not None and evidence["Published_Time"] < raised:
                # The headline came before we started watching - often the very
                # news that created the item. Not an outcome; don't show it.
                dropped += 1
                continue
            resolved_words.append(words)
            verdicts.append((mood, f, item, evidence))
    waiting = sum(
        1 for p in pending_words
        if not any(_overlap(p, s) >= SAME_ITEM for s in resolved_words)
    )
    return verdicts, waiting, dropped


def _compute(symbol: str) -> dict:
    now = datetime.datetime.now()
    moods = db.fetch_all_raw(
        """
        SELECT Record_Time, Watch_Items_JSON, Watch_Followups_JSON
        FROM dbo.Market_Mood
        WHERE Asset_Symbol = ? AND Is_Excluded = 0 AND Market_Mood <> 'Parsing Failed' AND Record_Time >= ?
        ORDER BY Record_Time
        """,
        (symbol, now - LOOKBACK),
    )
    headlines = db.fetch_all_raw(
        f"""
        SELECT Article_Title, Source_Name, Source_URL, Sentiment, Importance,
               COALESCE(Published_Time, Record_Time) AS Published_Time
        FROM dbo.Market_Signals
        WHERE Asset_Symbol = ? AND COALESCE(Published_Time, Record_Time) >= ?
          AND {impact.RELEVANT_SIGNAL_SQL}
        """,
        (symbol, now - LOOKBACK - EVIDENCE_WINDOW),
    )

    resolved: list[dict] = []
    verdicts, waiting, dropped = pick_verdicts(moods, headlines)
    for mood, f, item, evidence in verdicts:
        raised = first_raised(item, moods, mood["Record_Time"]) or mood["Record_Time"]
        price_raised = _price_at(symbol, raised)
        resolved.append(
            {
                "Item": item,
                "Outcome": f["outcome"],
                "First_Raised": raised.isoformat(),
                "Reported": mood["Record_Time"].isoformat(),
                "Evidence": {
                    "Title": evidence["Article_Title"],
                    "Source": evidence.get("Source_Name"),
                    "Url": evidence.get("Source_URL"),
                    "Time": evidence["Published_Time"].isoformat(),
                    "Rating": impact.normalize_sentiment(evidence.get("Sentiment")),
                },
                "Price_Change_To_News_Percent": _change(price_raised, _price_at(symbol, evidence["Published_Time"])),
                "Price_Change_Since_Percent": _change(price_raised, _price_at(symbol, now)),
            }
        )
    return {
        "Asset_Symbol": symbol,
        "Items": resolved[:MAX_ITEMS],
        "Waiting": waiting,
        "Unverified_Dropped": dropped,
        "Started": "2026-12-23",
    }


def build_watch_followup(symbol: str) -> dict:
    with _lock:
        cached = _cache.get(symbol)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
    result = _compute(symbol)
    with _lock:
        _cache[symbol] = (time.monotonic(), result)
    return result
