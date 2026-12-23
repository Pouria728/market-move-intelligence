"""The business behind the price: Nvidia's reported quarterly results, from
the SEC's free XBRL data (data.sec.gov companyfacts), plus how the stock
reacted to the last earnings reports.

Only official numbers. The company's own forecast for each quarter comes
from its earnings press releases (guidance.py, needs SEC_CONTACT_EMAIL);
Wall Street's estimates are not in any free official source and are not
guessed.

Quarter values:
  - 10-Q facts with a ~3-month duration are used as they are;
  - Q4 is never reported on its own (the 10-K gives the full year), so it is
    the full year minus the first nine months, when both are reported for
    the same fiscal year. Per-share earnings are not additive, so Q4 EPS is
    left out.
When a later filing repeats a quarter (e.g. as last year's comparison), the
most recently filed value wins.

Nvidia's fiscal year ends in late January, so the quarter ending in October
2026 is Q3 of fiscal 2027.
"""

import datetime
import json
import pathlib
import threading
import urllib.request
from typing import Optional

from . import cloud_spending, events, guidance, tsmc

CIK = "0001045810"
FACTS_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
FILINGS_URL = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={CIK}&type=10-&dateb=&owner=include&count=40"
# A plain client name, no personal contact details.
USER_AGENT = "MarketMoveIntelligence dashboard (personal research project)"
CACHE_FILE = pathlib.Path(__file__).resolve().parent.parent / "cache" / "sec_nvda_companyfacts.json"
REFRESH_AFTER = datetime.timedelta(hours=12)
QUARTERS_SHOWN = 6

CONCEPTS = {
    "revenue": "Revenues",
    "grossProfit": "GrossProfit",
    "operatingIncome": "OperatingIncomeLoss",
    "netIncome": "NetIncomeLoss",
    "eps": "EarningsPerShareDiluted",
}

_lock = threading.Lock()
_memo: dict = {}


def _date(text: str) -> datetime.date:
    return datetime.date.fromisoformat(text)


def fiscal_label(end: datetime.date) -> tuple[int, int]:
    """(fiscal year, quarter) for a Nvidia quarter ending on `end`."""
    year = end.year + 1 if end.month >= 2 else end.year
    quarter = {4: 1, 5: 1, 7: 2, 8: 2, 10: 3, 11: 3, 1: 4, 2: 4}.get(end.month)
    if quarter is None:
        quarter = (end.month - 2) // 3 + 1
    return year, quarter


def _latest_by_period(rows: list[dict]) -> dict[tuple, dict]:
    best: dict[tuple, dict] = {}
    for r in rows:
        if r.get("form") not in ("10-Q", "10-K", "10-Q/A", "10-K/A") or "start" not in r:
            continue
        key = (r["start"], r["end"])
        if key not in best or r["filed"] > best[key]["filed"]:
            best[key] = r
    return best


def quarterly_values(rows: list[dict], additive: bool = True) -> dict[str, dict]:
    """end date (ISO) -> {"value", "filed", "form"} for every fiscal quarter."""
    periods = _latest_by_period(rows)
    out = {}
    for (start, end), r in periods.items():
        days = (_date(end) - _date(start)).days
        if 80 <= days <= 100:
            out[end] = {"value": r["val"], "filed": r["filed"], "form": r["form"]}
    if not additive:
        return out
    # Q4 = full year minus the first nine months of the same fiscal year.
    for (start, end), r in periods.items():
        days = (_date(end) - _date(start)).days
        if not 350 <= days <= 380 or end in out:
            continue
        nine = [p for (s, e), p in periods.items() if s == start and 260 <= (_date(e) - _date(s)).days <= 285]
        if nine:
            out[end] = {"value": r["val"] - nine[0]["val"], "filed": r["filed"], "form": r["form"]}
    return out


def _growth(now: Optional[float], before: Optional[float]) -> Optional[float]:
    if now is None or before in (None, 0):
        return None
    return round((now - before) / abs(before) * 100, 1)


def build_quarters(facts: dict) -> list[dict]:
    """Newest first: revenue, growth vs a year ago and vs the quarter before,
    gross and net margins, net income and EPS."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    series = {}
    for name, concept in CONCEPTS.items():
        units = gaap.get(concept, {}).get("units", {})
        rows = next(iter(units.values()), [])
        series[name] = quarterly_values(rows, additive=(name != "eps"))

    ends = sorted(series["revenue"], reverse=True)
    quarters = []
    for end in ends:
        end_date = _date(end)
        year_ago = [e for e in series["revenue"] if abs((end_date - _date(e)).days - 364) <= 10]
        before = [e for e in series["revenue"] if 80 <= (end_date - _date(e)).days <= 100]
        revenue = series["revenue"][end]["value"]

        def value(name):
            item = series[name].get(end)
            return None if item is None else item["value"]

        gross, net = value("grossProfit"), value("netIncome")
        fy, q = fiscal_label(end_date)
        quarters.append({
            "end": end,
            "label": f"Q{q} fiscal {fy}",
            "fiscalYear": fy,
            "quarter": q,
            "filed": series["revenue"][end]["filed"],
            "form": series["revenue"][end]["form"],
            "revenue": revenue,
            "growthYearPercent": _growth(revenue, series["revenue"][year_ago[0]]["value"]) if year_ago else None,
            "growthQuarterPercent": _growth(revenue, series["revenue"][before[0]]["value"]) if before else None,
            "grossMarginPercent": None if gross is None else round(gross / revenue * 100, 1),
            "netIncome": net,
            "netMarginPercent": None if net is None else round(net / revenue * 100, 1),
            "eps": value("eps"),
        })
    return quarters


def _download() -> dict:
    request = urllib.request.Request(FACTS_URL, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _load_facts(now: datetime.datetime) -> tuple[Optional[dict], Optional[datetime.datetime]]:
    """Cached SEC data, refreshed when older than REFRESH_AFTER. If the SEC
    can't be reached, the last saved copy is used."""
    saved_at = None
    if CACHE_FILE.exists():
        saved_at = datetime.datetime.fromtimestamp(CACHE_FILE.stat().st_mtime)
    if saved_at is None or now - saved_at > REFRESH_AFTER:
        try:
            facts = _download()
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(facts), encoding="utf-8")
            return facts, now
        except Exception:  # noqa: BLE001 - fall back to the saved copy
            pass
    if saved_at is None:
        return None, None
    return json.loads(CACHE_FILE.read_text(encoding="utf-8")), saved_at


def _forecast_view(f: dict) -> dict:
    return {
        "revenue": f["revenue"],
        "plusMinusPercent": f["revenuePlusMinusPercent"],
        "grossMarginLow": f.get("grossMarginLow"),
        "grossMarginHigh": f.get("grossMarginHigh"),
        "extraWeek": f.get("extraWeek", False),
        "givenOn": f["givenOn"],
        "url": f"{guidance.ARCHIVE}/{f['accession'].replace('-', '')}/",
    }


def _earnings_reactions(now: datetime.datetime) -> dict:
    """Next-day moves after past Nvidia earnings reports, newest first."""
    data = events.build_upcoming_events()
    for e in data.get("events", []):
        if e["kind"] == "nvda_earnings":
            history = (e.get("history") or {}).get("NVDA")
            if history:
                return history
    return {}


def build_fundamentals() -> dict:
    now = datetime.datetime.now()
    with _lock:
        hit = _memo.get("nvda")
        if hit and now - hit[0] < datetime.timedelta(minutes=30):
            return hit[1]
    facts, saved_at = _load_facts(now)
    quarters = build_quarters(facts)[:QUARTERS_SHOWN] if facts else []
    forecasts = guidance.forecasts()
    next_forecast = None
    for item in quarters:
        f = forecasts.get((item["fiscalYear"], item["quarter"]))
        item["forecast"] = _forecast_view(f) if f else None
        item["versusForecast"] = guidance.versus_forecast(item["revenue"], f) if f else None
    if quarters:
        fy, q = quarters[0]["fiscalYear"], quarters[0]["quarter"]
        upcoming = (fy + 1, 1) if q == 4 else (fy, q + 1)
        f = forecasts.get(upcoming)
        if f:
            next_forecast = _forecast_view(f)
            next_forecast["label"] = f"Q{upcoming[1]} fiscal {upcoming[0]}"
            year_ago = next((x for x in quarters if (x["fiscalYear"], x["quarter"]) == (upcoming[0] - 1, upcoming[1])), None)
            next_forecast["growthYearPercent"] = _growth(f["revenue"], year_ago["revenue"]) if year_ago else None
    data = {
        "nextForecast": next_forecast,
        "forecastsAvailable": bool(forecasts),
        "symbol": "NVDA",
        "quarters": quarters,
        "earningsReactions": _earnings_reactions(now),
        # What Nvidia's biggest customers spend on buildings and equipment.
        "cloudSpending": cloud_spending.build_cloud_spending(),
        # TSMC makes Nvidia's chips; its sales come out every month.
        "tsmcMonthly": tsmc.build_tsmc_monthly(),
        "source": "SEC filings (10-Q / 10-K), via data.sec.gov",
        "sourceUrl": FILINGS_URL,
        "checkedAt": saved_at.astimezone().isoformat() if saved_at else None,
        "notIncluded": (
            "Wall Street's estimates are not in any free official source, so they are not shown."
            if forecasts
            else "The company's own outlook for next quarter and Wall Street's estimates are not in this free official data, so they are not shown."
        ),
    }
    with _lock:
        _memo["nvda"] = (now, data)
    return data
