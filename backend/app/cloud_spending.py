"""How much Nvidia's biggest customers are spending on buildings and
equipment - the money behind AI data centers.

Microsoft, Alphabet (Google), Amazon and Meta are among Nvidia's largest
buyers, and their capital spending is the clearest public number for how
much AI hardware is being bought. Each reports it every quarter in its SEC
filings (the "payments for property and equipment" line of the cash-flow
statement), free from data.sec.gov - the same source as fundamentals.py.

Cash-flow lines are reported from the start of the company's fiscal year
(3, 6, 9 and 12 months), so a quarter is the difference between two
consecutive reports with the same start. Quarters are lined up by the
calendar quarter they end in (Microsoft's fiscal year ends in June, but its
quarters still end in March, June, September and December).
"""

import datetime
import json
import pathlib
import threading
import urllib.request
from typing import Optional

# Same contact line as fundamentals.py (not imported from it: fundamentals
# imports this module).
USER_AGENT = "MarketMoveIntelligence dashboard (personal research project)"

COMPANIES = {
    # name: (CIK, cash-flow tag for capital spending)
    "Microsoft": (789019, "PaymentsToAcquirePropertyPlantAndEquipment"),
    "Alphabet": (1652044, "PaymentsToAcquirePropertyPlantAndEquipment"),
    "Amazon": (1018724, "PaymentsToAcquireProductiveAssets"),
    "Meta": (1326801, "PaymentsToAcquirePropertyPlantAndEquipment"),
}
URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/{tag}.json"
CACHE_DIR = pathlib.Path(__file__).resolve().parent.parent / "cache"
REFRESH_AFTER = datetime.timedelta(hours=12)
QUARTERS_SHOWN = 5
_lock = threading.Lock()
_memo: dict = {}


def _date(text: str) -> datetime.date:
    return datetime.date.fromisoformat(text)


def quarters_from_year_to_date(rows: list[dict]) -> dict[str, float]:
    """end date (ISO) -> that quarter's value, from 10-Q/10-K rows that count
    from the start of the fiscal year. The latest filing of a period wins."""
    best: dict[tuple, dict] = {}
    for r in rows:
        if r.get("form") not in ("10-Q", "10-K", "10-Q/A", "10-K/A") or "start" not in r:
            continue
        key = (r["start"], r["end"])
        if key not in best or r["filed"] > best[key]["filed"]:
            best[key] = r
    by_start: dict[str, list] = {}
    for (start, end), r in best.items():
        by_start.setdefault(start, []).append((end, float(r["val"])))
    out: dict[str, float] = {}
    for start, periods in by_start.items():
        periods.sort()
        previous_end, previous_value = start, 0.0
        for end, value in periods:
            days = (_date(end) - _date(previous_end)).days
            if 80 <= days <= 100:
                out.setdefault(end, value - previous_value)
            previous_end, previous_value = end, value
    return out


def calendar_quarter(end: str) -> tuple[int, int]:
    d = _date(end)
    # A quarter ending a few days into the next month still belongs to the
    # month before (some fiscal calendars end on the last Saturday).
    if d.day <= 7:
        d -= datetime.timedelta(days=8)
    return d.year, (d.month - 1) // 3 + 1


def quarter_label(year: int, quarter: int) -> str:
    return {1: "Jan–Mar", 2: "Apr–Jun", 3: "Jul–Sep", 4: "Oct–Dec"}[quarter] + f" {year}"


def combine(per_company: dict[str, dict[str, float]]) -> list[dict]:
    """Calendar quarters where every company has reported, newest first,
    with the total and the change against the same quarter a year before."""
    by_quarter: dict[tuple, dict] = {}
    for name, values in per_company.items():
        for end, value in values.items():
            by_quarter.setdefault(calendar_quarter(end), {})[name] = value
    complete = {q: v for q, v in by_quarter.items() if len(v) == len(per_company)}
    rows = []
    for (year, quarter) in sorted(complete, reverse=True):
        values = complete[(year, quarter)]
        total = sum(values.values())
        year_ago = complete.get((year - 1, quarter))
        rows.append(
            {
                "label": quarter_label(year, quarter),
                "year": year,
                "quarter": quarter,
                "total": round(total),
                "byCompany": {k: round(v) for k, v in sorted(values.items())},
                "growthYearPercent": (
                    round((total - sum(year_ago.values())) / sum(year_ago.values()) * 100, 1) if year_ago else None
                ),
            }
        )
    return rows


def _company_rows(name: str, cik: int, tag: str, now: datetime.datetime) -> Optional[list]:
    cache = CACHE_DIR / f"sec_capex_{name.lower()}.json"
    if cache.exists() and now - datetime.datetime.fromtimestamp(cache.stat().st_mtime) < REFRESH_AFTER:
        return json.loads(cache.read_text(encoding="utf-8"))
    try:
        request = urllib.request.Request(URL.format(cik=cik, tag=tag), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=30) as response:
            rows = json.loads(response.read())["units"]["USD"]
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(rows), encoding="utf-8")
        return rows
    except (OSError, ValueError, KeyError):
        # Offline or SEC busy: an older copy beats nothing.
        return json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else None


def build_cloud_spending() -> Optional[dict]:
    now = datetime.datetime.now()
    with _lock:
        hit = _memo.get("all")
        if hit and now - hit[0] < datetime.timedelta(minutes=30):
            return hit[1]
    per_company = {}
    for name, (cik, tag) in COMPANIES.items():
        rows = _company_rows(name, cik, tag, now)
        if rows is None:
            return None
        per_company[name] = quarters_from_year_to_date(rows)
    quarters = combine(per_company)[:QUARTERS_SHOWN]
    data = {
        "companies": list(COMPANIES),
        "quarters": quarters,
        "source": "Each company's SEC filings (cash-flow statement), via data.sec.gov",
    } if quarters else None
    with _lock:
        _memo["all"] = (now, data)
    return data
