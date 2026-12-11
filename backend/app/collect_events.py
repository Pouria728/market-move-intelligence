"""Keeps dbo.Economic_Events filled with the scheduled events that move both
assets - past ones (for "what the price did the previous times") and upcoming
ones (for the countdowns).

Sources (official, free, no key):
  - Fed rate decisions: the Federal Reserve's FOMC calendar page. The
    decision is published at 2:00 pm New York time on the meeting's last day.
  - Inflation (CPI), jobs (Employment Situation) and spending/PCE inflation
    (Personal Income and Outlays): the St. Louis Fed's FRED release
    calendar, which carries the official release dates and times (US Central
    time). FRED lists a release only once its date is officially set.
  - Nvidia earnings: Nvidia's own "Sets Conference Call for ... Financial
    Results" press release, already in Market_Signals via the n8n pipeline.
    Nvidia reports after the market closes (about 4:20 pm New York time).

Run from app.collect_background; it refreshes at most every REFRESH hours.
"""

import datetime
import logging
import re
import urllib.request
from zoneinfo import ZoneInfo
from typing import Optional

from . import db

REFRESH = datetime.timedelta(hours=12)
NEW_YORK = ZoneInfo("America/New_York")
CHICAGO = ZoneInfo("America/Chicago")
USER_AGENT = "BTC-NVDA-Dashboard/1.0 (personal research)"

FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FRED_URL = "https://fred.stlouisfed.org/releases/calendar?rid={rid}&vs={start}&ve={end}"
FRED_RELEASES = {
    "cpi": (10, "Inflation report (CPI)", "https://www.bls.gov/cpi/"),
    "jobs": (50, "Jobs report", "https://www.bls.gov/ces/"),
    "pce": (54, "Spending and PCE inflation report", "https://www.bea.gov/data/personal-consumption-expenditures-price-index"),
}
MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], start=1)}
SHORT_MONTHS = {k[:3]: v for k, v in MONTHS.items()}


def _get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def _local(aware: datetime.datetime) -> datetime.datetime:
    return aware.astimezone().replace(tzinfo=None)


def _text(html: str) -> str:
    html = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
    html = re.sub(r"<[^>]+>", "|", html)
    return re.sub(r"\s*\|[\s|]*", "|", html)


def fed_decisions() -> list[tuple]:
    html = _get(FED_URL)
    heads = [(m.start(), int(m.group(1))) for m in re.finditer(r"(\d{4}) FOMC Meetings", html)]
    events = []
    for i, (pos, year) in enumerate(sorted(heads)):
        end = sorted(heads)[i + 1][0] if i + 1 < len(heads) else len(html)
        for month_label, days in re.findall(
            r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<',
            html[pos:end], re.S,
        ):
            days = days.strip()
            if not re.fullmatch(r"\d+-\d+\*?", days):
                continue  # notation votes, unscheduled calls
            last_day = int(days.rstrip("*").split("-")[1])
            month_name = month_label.split("/")[-1].strip()
            month = MONTHS.get(month_name) or SHORT_MONTHS.get(month_name[:3])
            if not month:
                continue
            ny = datetime.datetime(year, month, last_day, 14, 0, tzinfo=NEW_YORK)
            events.append(("fed", _local(ny), "Fed interest-rate decision", "Federal Reserve", FED_URL))
    return events


def fred_releases(today: datetime.date) -> list[tuple]:
    start = (today - datetime.timedelta(days=400)).isoformat()
    end = (today + datetime.timedelta(days=200)).isoformat()
    events = []
    for kind, (rid, title, source_url) in FRED_RELEASES.items():
        text = _text(_get(FRED_URL.format(rid=rid, start=start, end=end)))
        for day, clock in re.findall(
            r"(?:Monday|Tuesday|Wednesday|Thursday|Friday) ([A-Z][a-z]+ \d+, \d{4})\|(?:Updated\|)?(\d+:\d+ [ap]m)\|", text
        ):
            moment = datetime.datetime.strptime(f"{day} {clock}", "%B %d, %Y %I:%M %p").replace(tzinfo=CHICAGO)
            events.append((kind, _local(moment), title, "FRED release calendar (St. Louis Fed)", source_url))
    return events


def _date_in(text: str, after: datetime.date) -> Optional[datetime.date]:
    m = re.search(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2})\b", text or "")
    if not m:
        return None
    day = datetime.date(after.year, MONTHS[m.group(1)], int(m.group(2)))
    return day if day >= after else day.replace(year=after.year + 1)


def nvidia_earnings() -> list[tuple]:
    rows = db.fetch_all_raw(
        """
        SELECT s.Record_Time, s.Article_Title, s.Summary, s.Source_URL
        FROM dbo.Market_Signals s
        WHERE s.Asset_Symbol = 'NVDA'
          AND s.Article_Title LIKE '%Sets Conference Call for%Results%'
        """,
        (),
    )
    events = []
    for r in rows:
        day = _date_in(r["Summary"], r["Record_Time"].date())
        if not day:
            continue
        ny = datetime.datetime(day.year, day.month, day.day, 16, 20, tzinfo=NEW_YORK)
        events.append(("nvda_earnings", _local(ny), "Nvidia earnings report", "Nvidia press release", r["Source_URL"]))
    return events


def _save(events: list[tuple]) -> int:
    saved = 0
    with db.get_connection() as conn:
        cursor = conn.cursor()
        for kind, moment, title, source, url in events:
            cursor.execute(
                """
                MERGE dbo.Economic_Events AS t
                USING (SELECT ? AS Event_Kind, ? AS Event_Time_Local) AS s
                  ON t.Event_Kind = s.Event_Kind AND t.Event_Time_Local = s.Event_Time_Local
                WHEN MATCHED THEN UPDATE SET Title = ?, Source_Name = ?, Source_URL = ?, Updated_At = SYSDATETIME()
                WHEN NOT MATCHED THEN INSERT (Event_Kind, Event_Time_Local, Title, Source_Name, Source_URL)
                     VALUES (?, ?, ?, ?, ?);
                """,
                (kind, moment, title, source, url, kind, moment, title, source, url),
            )
            saved += 1
        conn.commit()
    return saved


def collect_if_due(force: bool = False) -> Optional[int]:
    """Refresh the calendar; None when it was refreshed recently."""
    last = db.fetch_all_raw("SELECT MAX(Updated_At) AS Last FROM dbo.Economic_Events", ())
    last_time = last[0]["Last"] if last else None
    if not force and last_time and datetime.datetime.now() - last_time < REFRESH:
        return None
    total = 0
    for name, collect in (
        ("Fed", fed_decisions),
        ("FRED", lambda: fred_releases(datetime.date.today())),
        ("Nvidia earnings", nvidia_earnings),
    ):
        try:
            total += _save(collect())
        except Exception:
            # One source failing must not stop the others; the table keeps
            # the last good dates.
            logging.exception("Events: %s calendar failed", name)
    return total


if __name__ == "__main__":
    print(collect_if_due(force=True))
