"""Nvidia's own forecast for the next quarter (its "outlook"), read from the
earnings press release it files with the SEC (form 8-K, item 2.02,
exhibit 99.1), e.g.:

    "NVIDIA's outlook for the fourth quarter of fiscal 2027 ... Revenue is
     expected to be $130.0 billion, plus or minus 3%."

The SEC filings archive (www.sec.gov) refuses automated requests without a
contact email in the User-Agent, so this only runs when SEC_CONTACT_EMAIL is
set in the local .env. Filings never change, so each press release is read
once and kept in backend/cache; the list of filings is checked at most every
12 hours. About four press releases a year.
"""

import datetime
import html
import json
import pathlib
import re
import threading
import urllib.request
from typing import Optional

from . import config

CIK = "1045810"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK0001045810.json"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/" + CIK
CACHE_FILE = pathlib.Path(__file__).resolve().parent.parent / "cache" / "sec_nvda_guidance.json"
CHECK_EVERY = datetime.timedelta(hours=12)
RELEASES_KEPT = 6
PARSER_VERSION = 3   # cached releases read by an older parser are read again

QUARTER_WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4}

_lock = threading.Lock()
_checked_at: Optional[datetime.datetime] = None


def _user_agent() -> Optional[str]:
    if not config.SEC_CONTACT_EMAIL:
        return None
    return f"MarketMoveIntelligence {config.SEC_CONTACT_EMAIL}"


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": _user_agent()})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def plain_text(raw_html: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw_html))
    text = text.replace("’", "'").replace("�", "'")
    return re.sub(r"\s+", " ", text)


def parse_outlook(text: str) -> Optional[dict]:
    """The outlook section of a press release -> target quarter, revenue
    forecast (midpoint and +/- percent) and gross margin range, or None."""
    head = re.search(
        r"outlook for the (first|second|third|fourth) quarter of fiscal (\d{4})(.{0,200}?)is as follows",
        text, re.IGNORECASE,
    )
    revenue = re.search(
        r"Revenue is expected to be \$([\d,.]+) (billion|million),? plus or minus (\d+(?:\.\d+)?)%",
        text, re.IGNORECASE,
    )
    if not head or not revenue:
        return None
    amount = float(revenue.group(1).replace(",", ""))
    amount *= 1e9 if revenue.group(2).lower() == "billion" else 1e6
    out = {
        "quarter": QUARTER_WORDS[head.group(1).lower()],
        "fiscalYear": int(head.group(2)),
        "extraWeek": "additional week" in head.group(3).lower() or "extra week" in head.group(3).lower(),
        "revenue": amount,
        "revenuePlusMinusPercent": float(revenue.group(3)),
    }
    # Two phrasings: "between 71.0% and 72.0%" (one range for both GAAP and
    # non-GAAP), or "74.9% and 75.0%, respectively, plus or minus 50 basis
    # points" (GAAP first, then non-GAAP). Our reported margin is GAAP.
    margin = re.search(
        r"gross margins? (?:are|is) expected to be between ([\d.]+)% and ([\d.]+)%",
        text, re.IGNORECASE,
    )
    if margin:
        out["grossMarginLow"], out["grossMarginHigh"] = float(margin.group(1)), float(margin.group(2))
    else:
        margin = re.search(
            r"gross margins? (?:are|is) expected to be ([\d.]+)%.{0,80}?plus or minus (\d+) basis points",
            text, re.IGNORECASE,
        )
        if margin:
            mid, bp = float(margin.group(1)), float(margin.group(2)) / 100
            out["grossMarginLow"], out["grossMarginHigh"] = round(mid - bp, 2), round(mid + bp, 2)
    return out


def _press_release_text(accession: str) -> Optional[str]:
    folder = f"{ARCHIVE}/{accession.replace('-', '')}"
    listing = json.loads(_get(f"{folder}/index.json"))
    names = [item["name"] for item in listing["directory"]["item"] if item["name"].lower().endswith(".htm")]
    # The press release is usually named like q3fy27pr.htm; otherwise try the
    # other documents until one has an outlook section.
    names.sort(key=lambda n: (not re.search(r"pr\.htm$", n, re.IGNORECASE), "index" in n.lower()))
    for name in names[:6]:
        text = plain_text(_get(f"{folder}/{name}").decode("utf-8", "replace"))
        if "outlook" in text.lower() and "expected to be" in text.lower():
            return text
    return None


def _load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def refresh(now: Optional[datetime.datetime] = None) -> dict:
    """Read any earnings press releases not seen yet. Returns the cache:
    accession -> {"filed", "outlook" or None}."""
    global _checked_at
    now = now or datetime.datetime.now()
    with _lock:
        cache = _load_cache()
        if not _user_agent() or (_checked_at and now - _checked_at < CHECK_EVERY):
            return cache
        _checked_at = now
        try:
            recent = json.loads(_get(SUBMISSIONS_URL))["filings"]["recent"]
            releases = [
                (recent["accessionNumber"][i], recent["filingDate"][i])
                for i, form in enumerate(recent["form"])
                if form == "8-K" and "2.02" in (recent["items"][i] or "")
            ][:RELEASES_KEPT]
            for accession, filed in releases:
                if cache.get(accession, {}).get("parser") == PARSER_VERSION:
                    continue
                text = _press_release_text(accession)
                cache[accession] = {
                    "filed": filed,
                    "parser": PARSER_VERSION,
                    "outlook": parse_outlook(text) if text else None,
                }
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(cache, indent=1), encoding="utf-8")
        except Exception:  # noqa: BLE001 - keep what we already have
            pass
        return cache


def forecasts() -> dict[tuple[int, int], dict]:
    """(fiscal year, quarter) -> the company's forecast for that quarter,
    with the date of the press release it was given in."""
    out = {}
    for accession, item in refresh().items():
        o = item.get("outlook")
        if o:
            out[(o["fiscalYear"], o["quarter"])] = {**o, "givenOn": item["filed"], "accession": accession}
    return out


def versus_forecast(actual: float, forecast: dict) -> dict:
    """Actual revenue against the company's own forecast range."""
    mid = forecast["revenue"]
    band = mid * forecast["revenuePlusMinusPercent"] / 100
    if actual > mid + band:
        verdict = "above"
    elif actual < mid - band:
        verdict = "below"
    else:
        verdict = "within"
    return {"verdict": verdict, "differencePercent": round((actual - mid) / mid * 100, 1)}
