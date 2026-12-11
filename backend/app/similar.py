"""Has this happened before? For one headline, the most similar EARLIER
headlines about the same asset and what the price did after each.

Similarity (no outside service, all local):
  - word overlap of title + summary, weighted so rare words count more than
    common ones (TF-IDF cosine). The asset's own name is ignored - every
    headline has it;
  - plus small bonuses for the same AI story label, the same kind of news
    and the same good/bad reading.
  A past headline always needs some word overlap: MIN_TEXT, or the lower
  MIN_TEXT_SAME_STORY with the same story label (the AI sometimes reuses a
  story label for an unrelated headline, so the label alone is not enough).

Honest counting:
  - only headlines published before this one, already measured, and not
    mixed up with other important news landing on the same move;
  - one per day: several outlets covering the same past event are one
    case, not several;
  - with fewer than MIN_CASES similar cases nothing is concluded.
"""

import datetime
import math
import re
import statistics
import threading
from collections import Counter
from typing import Optional

from . import impact

CACHE_FOR = datetime.timedelta(minutes=10)
MIN_TEXT = 0.20
MIN_TEXT_SAME_STORY = 0.12  # story labels are AI-made and sometimes reused too eagerly
MIN_CASES = 3
TOP = 5
SAME_EVENT = datetime.timedelta(hours=24)

ASSET_WORDS = {
    "NVDA": {"nvidia", "nvda", "nvidias"},
    "BTC": {"bitcoin", "btc", "bitcoins", "crypto", "cryptocurrency"},
}
STOP = set("""
a an the and or but of to in on for with at by from as is are was were be been being it its this that these those
has have had will would could should may might can not no new says said say after over into about up down out than
more most less very just now how why what when who which while amid ahead per year week day today report reports
since until still also even back again first last largest biggest highest lowest record million billion trillion
price prices percent shares stock stocks market markets news latest
january february march april may june july august september october november december
monday tuesday wednesday thursday friday saturday sunday
""".split())

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()


def _tokens(text: str, asset_words: set) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9]+", (text or "").lower())
    return [w for w in words if len(w) > 2 and w not in STOP and w not in asset_words]


def _index(symbol: str) -> dict:
    now = datetime.datetime.now()
    with _lock:
        hit = _cache.get(symbol)
        if hit and now - hit[0] < CACHE_FOR:
            return hit[1]
    entries = impact.build_news_impact(symbol, limit=100000)
    asset_words = ASSET_WORDS.get(symbol, set())
    docs = [Counter(_tokens(f"{e.get('Article_Title')} {e.get('Summary')}", asset_words)) for e in entries]
    df = Counter(w for d in docs for w in d)
    n = len(docs) or 1
    idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}
    vectors = []
    for d in docs:
        v = {w: tf * idf[w] for w, tf in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vectors.append({w: x / norm for w, x in v.items()})
    data = {"entries": entries, "vectors": vectors, "by_id": {e["Signal_ID"]: i for i, e in enumerate(entries)}}
    with _lock:
        _cache[symbol] = (now, data)
    return data


def _cosine(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def _change(e: dict) -> Optional[float]:
    return e.get("Change_24h_Percent") if e.get("Change_24h_Percent") is not None else e.get("Change_1h_Percent")


def build_similar(symbol: str, signal_id: int) -> Optional[dict]:
    data = _index(symbol)
    i = data["by_id"].get(signal_id)
    if i is None:
        return None
    target, tv = data["entries"][i], data["vectors"][i]
    t_time = datetime.datetime.fromisoformat(target["Event_Time"])

    scored = []
    for j, e in enumerate(data["entries"]):
        if j == i:
            continue
        e_time = datetime.datetime.fromisoformat(e["Event_Time"])
        if e_time >= t_time - impact.MARKET_MOVE_SPAN:
            continue  # only earlier news, and not part of this same move
        if _change(e) is None or e.get("Later_News_In_Hour") or e.get("Closed_Market_Mixed"):
            continue
        text = _cosine(tv, data["vectors"][j])
        same_story = bool(target.get("Story")) and target.get("Story") == e.get("Story")
        if text < (MIN_TEXT_SAME_STORY if same_story else MIN_TEXT):
            continue
        score = text + (0.2 if same_story else 0) \
            + (0.1 if e.get("Category") == target.get("Category") else 0) \
            + (0.05 if e.get("Sentiment") == target.get("Sentiment") else 0)
        scored.append((score, e_time, e, same_story))

    cases, taken = [], []
    for score, e_time, e, same_story in sorted(scored, key=lambda x: -x[0]):
        if any(abs(e_time - t) < SAME_EVENT for t in taken):
            continue
        taken.append(e_time)
        cases.append((score, e, same_story))
        if len(cases) >= TOP:
            break

    changes = [_change(e) for _, e, _ in cases]
    outcomes = Counter(e.get("Outcome") for _, e, _ in cases)
    summary = {
        "cases": len(cases),
        "enough": len(cases) >= MIN_CASES,
        "typicalMovePercent": round(statistics.median(abs(c) for c in changes), 2) if changes else None,
        "up": sum(1 for c in changes if c > 0),
        "down": sum(1 for c in changes if c < 0),
        "confirmed": outcomes.get("Confirmed", 0),
        "against": outcomes.get("Against Call", 0),
        "unclear": len(cases) - outcomes.get("Confirmed", 0) - outcomes.get("Against Call", 0),
    }
    return {
        "signalId": signal_id,
        "benchmark": target.get("Benchmark_Symbol"),
        "summary": summary,
        "cases": [
            {
                "signalId": e["Signal_ID"],
                "title": e.get("Article_Title"),
                "sourceUrl": e.get("Source_URL"),
                "eventTime": e.get("Event_Time"),
                "sentiment": e.get("Sentiment"),
                "category": e.get("Category"),
                "sameStory": same_story,
                "changePercent": _change(e),
                "horizon": "next day" if e.get("Change_24h_Percent") is not None else "first hour",
                "outcome": e.get("Outcome"),
            }
            for _, e, same_story in cases
        ],
    }
