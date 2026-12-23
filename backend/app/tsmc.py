"""TSMC's monthly sales - the earliest public read on chip demand.

TSMC makes nearly all of Nvidia's chips and reports its sales every month,
around the 10th, weeks before any quarterly report. Its own website refuses
automated requests (not bypassed); the same report is filed with the SEC as
a 6-K ("TSMC ... Revenue Report"), read from the archive with the contact
email the SEC requires (config.SEC_CONTACT_EMAIL, as guidance.py does).

Each report's opening sentence has a fixed form:
  "revenue for November 2026 was approximately NT$561.91 billion, a decrease
   of 4.3 percent from October 2026 and an increase of 63.5 percent from
   November 2025. Revenue for January through November 2026 totaled
   NT$5,047.52 billion, an increase of 45.3 percent compared to ..."
Parsed reports are cached per filing (backend/cache), so each is read once.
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

CIK = 1046179
SUBMISSIONS_URL = f"https://data.sec.gov/submissions/CIK{CIK:010d}.json"
DOC_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
CACHE_FILE = pathlib.Path(__file__).resolve().parent.parent / "cache" / "sec_tsmc_monthly.json"
CHECK_EVERY = datetime.timedelta(hours=12)
MONTHS_SHOWN = 12
PARSER_VERSION = 1

_lock = threading.Lock()
_memo: dict = {}

_SIGNED = r"an? (increase|decrease) of ([\d.]+) percent"
_SENTENCE = re.compile(
    rf"revenue for ([A-Z][a-z]+ \d{{4}}) was approximately NT\$([\d,.]+) billion, {_SIGNED} from [A-Z][a-z]+ \d{{4}}"
    rf" and {_SIGNED} from [A-Z][a-z]+ \d{{4}}"
)
_YEAR_TO_DATE = re.compile(rf"Revenue for January through [A-Z][a-z]+ \d{{4}} totaled NT\$[\d,.]+ billion, {_SIGNED}")


def _signed(word: str, number: str) -> float:
    return float(number) * (-1 if word == "decrease" else 1)


def parse_report(text: str) -> Optional[dict]:
    """The month's sales and changes from one report's text, or None."""
    flat = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)))
    m = _SENTENCE.search(flat)
    if not m:
        return None
    month = datetime.datetime.strptime(m.group(1), "%B %Y").date()
    ytd = _YEAR_TO_DATE.search(flat)
    return {
        "month": month.strftime("%Y-%m"),
        "label": month.strftime("%b %Y"),
        "revenueBillionTwd": float(m.group(2).replace(",", "")),
        "changeMonthPercent": _signed(m.group(3), m.group(4)),
        "changeYearPercent": _signed(m.group(5), m.group(6)),
        "yearToDateChangePercent": _signed(ytd.group(1), ytd.group(2)) if ytd else None,
    }


def _get(url: str, user_agent: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def _load_cache() -> dict:
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        return data if data.get("version") == PARSER_VERSION else {"version": PARSER_VERSION, "reports": {}}
    except (OSError, ValueError):
        return {"version": PARSER_VERSION, "reports": {}}


def refresh() -> dict:
    """Reads any new monthly report (at most every CHECK_EVERY)."""
    cache = _load_cache()
    checked = cache.get("checkedAt")
    if checked and datetime.datetime.now() - datetime.datetime.fromisoformat(checked) < CHECK_EVERY:
        return cache
    if not config.SEC_CONTACT_EMAIL:
        return cache
    try:
        recent = json.loads(_get(SUBMISSIONS_URL, "MarketMoveIntelligence research"))["filings"]["recent"]
        filings = [
            (recent["accessionNumber"][i], recent["primaryDocument"][i], recent["filingDate"][i])
            for i in range(len(recent["form"]))
            if recent["form"][i] == "6-K" and "revenue" in recent["primaryDocument"][i].lower()
        ][:MONTHS_SHOWN + 2]
        user_agent = f"MarketMoveIntelligence {config.SEC_CONTACT_EMAIL}"
        for accession, document, filed in filings:
            if accession in cache["reports"]:
                continue
            url = DOC_URL.format(cik=CIK, acc=accession.replace("-", ""), doc=document)
            parsed = parse_report(_get(url, user_agent).decode("utf-8", "ignore"))
            cache["reports"][accession] = {**parsed, "url": url, "filed": filed} if parsed else None
        cache["checkedAt"] = datetime.datetime.now().isoformat()
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")
    except (OSError, ValueError, KeyError):
        pass  # SEC busy or offline: keep what we have
    return cache


def build_tsmc_monthly() -> Optional[dict]:
    now = datetime.datetime.now()
    with _lock:
        hit = _memo.get("tsmc")
        if hit and now - hit[0] < datetime.timedelta(minutes=30):
            return hit[1]
    reports = [r for r in refresh()["reports"].values() if r]
    by_month = {}
    for r in sorted(reports, key=lambda r: r["filed"]):
        by_month[r["month"]] = r          # a later filing for a month wins
    months = sorted(by_month.values(), key=lambda r: r["month"], reverse=True)[:MONTHS_SHOWN]
    data = {
        "months": months,
        "source": "TSMC's monthly revenue reports, filed with the SEC (form 6-K)",
    } if months else None
    with _lock:
        _memo["tsmc"] = (now, data)
    return data
