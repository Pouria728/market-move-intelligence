"""Where did the AI get that? For each claim in the latest AI summary
(each sentence of "what is happening now", each risk, each opportunity), the
headline it most likely came from, with a link - so a reader can check a
scary claim instead of taking the AI's word for it.

The AI summary is written from this asset's headlines of the 48 hours before
it (n8n "Read Recent Market Signals"), so only those are searched. Matching
is local word overlap (TF-IDF cosine, the same method as similar.py, the
asset's own name ignored), and needs at least MIN_SHARED_WORDS words in
common. A claim with no headline above MIN_MATCH gets no
source, and the page says that instead of showing a weak match.
"""

import datetime
import json
import math
import re
import threading
from collections import Counter
from typing import Optional

from . import db, impact
from .similar import ASSET_WORDS, _tokens

WINDOW = datetime.timedelta(hours=48)
MIN_MATCH = 0.15   # checked by hand on real claims: right matches 0.15-0.79, wrong ones 0.14 and below
MIN_SHARED_WORDS = 2
CACHE_FOR = datetime.timedelta(minutes=5)

_cache: dict[str, tuple[datetime.datetime, dict]] = {}
_lock = threading.Lock()

# Sentence ends, but not "U.S." or "Dec. 11".
_SENTENCE_END = re.compile(r"(?<!\bU\.S)(?<!\b[A-Z])(?<!\bDec)(?<!\bInc)(?<!\bCorp)\.\s+(?=[A-Z])")


def sentences(text: Optional[str]) -> list[str]:
    parts = _SENTENCE_END.split((text or "").strip())
    return [p.strip().rstrip(".") + "." for p in parts if len(p.strip()) > 15]


def _vectors(docs: list[Counter]) -> tuple[list[dict], dict]:
    df = Counter(w for d in docs for w in d)
    n = len(docs) or 1
    idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}
    out = []
    for d in docs:
        v = {w: tf * idf[w] for w, tf in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        out.append({w: x / norm for w, x in v.items()})
    return out, idf


def _vector(tokens: list[str], idf: dict, unseen_idf: float) -> dict:
    """A claim's words that appear in no headline still count (as the rarest
    possible word), so a claim sharing one word with a headline but saying
    much else does not look like a close match."""
    counts = Counter(tokens)
    v = {w: tf * idf.get(w, unseen_idf) for w, tf in counts.items()}
    norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {w: x / norm for w, x in v.items()}


def best_sources(claims: list[str], headlines: list[dict], symbol: str) -> list[Optional[dict]]:
    """For each claim, the best-matching headline and its score, or None."""
    words = ASSET_WORDS.get(symbol, set())
    docs = [Counter(_tokens(f"{h['Article_Title']} {h.get('Summary') or ''}", words)) for h in headlines]
    vectors, idf = _vectors(docs)
    unseen_idf = math.log(1 + len(docs)) + 1
    found = []
    for claim in claims:
        cv = _vector(_tokens(claim, words), idf, unseen_idf)
        best, best_score = None, 0.0
        for h, hv in zip(headlines, vectors):
            if sum(1 for w in cv if w in hv) < MIN_SHARED_WORDS:
                continue
            score = sum(x * hv.get(w, 0.0) for w, x in cv.items())
            if score > best_score:
                best, best_score = h, score
        if best is None or best_score < MIN_MATCH:
            found.append(None)
            continue
        found.append({
            "title": best["Article_Title"],
            "source": best.get("Source_Name"),
            "url": best.get("Source_URL"),
            "time": best["Published_Time"].astimezone().isoformat(),
            "score": round(best_score, 2),
        })
    return found


def _items(raw: Optional[str]) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except ValueError:
        return []
    return [d["text"] for d in data if isinstance(d, dict) and d.get("text")]


def _compute(symbol: str) -> dict:
    mood = db.fetch_one(
        """
        SELECT TOP 1 Record_Time, What_Happened, Risks_JSON, Opportunities_JSON
        FROM dbo.Market_Mood
        WHERE Asset_Symbol = ? AND Is_Excluded = 0 AND Market_Mood <> 'Parsing Failed'
        ORDER BY Record_Time DESC, ID DESC
        """,
        (symbol,),
    )
    if not mood:
        return {"symbol": symbol, "claims": []}
    written = mood["Record_Time"]
    if isinstance(written, str):
        written = datetime.datetime.fromisoformat(written)
    headlines = db.fetch_all_raw(
        """
        SELECT Article_Title, Summary, Source_Name, Source_URL, Published_Time
        FROM dbo.Market_Signals
        WHERE Asset_Symbol = ? AND Published_Time BETWEEN ? AND ? AND {filter}
        """.format(filter=impact.RELEVANT_SIGNAL_SQL),
        (symbol, written - WINDOW, written),
    )
    claims = (
        [("now", c) for c in sentences(mood["What_Happened"])]
        + [("risk", c) for c in _items(mood["Risks_JSON"])]
        + [("opportunity", c) for c in _items(mood["Opportunities_JSON"])]
    )
    matches = best_sources([c for _, c in claims], headlines, symbol) if headlines else [None] * len(claims)
    return {
        "symbol": symbol,
        "writtenAt": written.astimezone().isoformat(),
        "headlinesSearched": len(headlines),
        "claims": [
            {"part": part, "text": text, "source": match}
            for (part, text), match in zip(claims, matches)
        ],
    }


def build_claim_sources(symbol: str) -> dict:
    now = datetime.datetime.now()
    with _lock:
        hit = _cache.get(symbol)
        if hit and now - hit[0] < CACHE_FOR:
            return hit[1]
    data = _compute(symbol)
    with _lock:
        _cache[symbol] = (now, data)
    return data
