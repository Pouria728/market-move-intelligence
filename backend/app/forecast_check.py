"""How often does the AI still predict the price, although it is told not to?

The site's filter (src/utils/noForecast.js) hides such sentences, so nobody
would notice if the instructions stopped working. This counts them in what the
AI really wrote (the database keeps every text unfiltered) and records the
result per day in Forecast_Filter_Daily. Run by app.collect_background every
10 minutes; to see the numbers:

    python -m app.forecast_check
"""
import datetime
import json
import re
from pathlib import Path

from . import db

# When the ban moved into the instructions and the answer format (n8n).
BAN_SINCE = datetime.datetime(2026, 12, 29, 19, 21)

_SHARED = json.loads((Path(__file__).parent / "forecast_patterns.json").read_text(encoding="utf-8"))
PATTERNS = [
    re.compile(re.sub(r"\{([A-Z]+)\}", lambda m: _SHARED["words"][m[1]], p), re.I)
    for p in _SHARED["patterns"]
]

TEXTS = {
    "headline": ("Market_Signals", ["Summary", "Market_State", "Short_Term_View", "Long_Term_View", "Analyst_Summary", "Market_Narrative"]),
    "summary": ("Market_Mood", ["What_Happened", "Why_It_Matters", "What_Changed", "Long_Term_View", "Market_Lesson",
                                "Case_For_Up", "Case_For_Down", "Risks_JSON", "Opportunities_JSON", "Scenarios_JSON"]),
}


def sentences(text) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'“])", (text or "").strip()) if s]


def is_price_forecast(sentence: str) -> bool:
    return any(p.search(sentence) for p in PATTERNS)


def _texts(value):
    """The plain texts in a column, which may hold JSON."""
    if not value or value[0] not in "[{":
        return [value]
    found = []

    def walk(part):
        if isinstance(part, dict):
            for key, inner in part.items():
                if key not in ("status", "when"):
                    walk(inner)
        elif isinstance(part, list):
            for inner in part:
                walk(inner)
        elif isinstance(part, str):
            found.append(part)

    try:
        walk(json.loads(value))
    except ValueError:
        return [value]
    return found


def count(rows: list[dict], columns: list[str]) -> dict[tuple, dict]:
    """(day, ban in the instructions?) -> answers, sentences, and how many of
    those the filter takes out."""
    totals = {}
    for row in rows:
        written = [s for c in columns for t in _texts(row[c]) for s in sentences(t)]
        key = (row["Record_Time"].date(), row["Record_Time"] >= BAN_SINCE)
        day = totals.setdefault(key, {"answers": 0, "sentences": 0, "caught": 0})
        day["answers"] += 1
        day["sentences"] += len(written)
        day["caught"] += sum(map(is_price_forecast, written))
    return totals


def record(everything: bool = False) -> int:
    """Count today and yesterday again; everything the first time, or when the
    patterns have changed."""
    if not everything and db.fetch_all_raw("SELECT TOP 1 1 AS x FROM dbo.Forecast_Filter_Daily"):
        since = datetime.datetime.combine(datetime.date.today() - datetime.timedelta(days=1), datetime.time())
    else:
        since = datetime.datetime(2026, 1, 1)
    saved = 0
    for kind, (table, columns) in TEXTS.items():
        rows = db.fetch_all_raw(f"SELECT Record_Time, {', '.join(columns)} FROM dbo.{table} WHERE Record_Time >= ?", (since,))
        with db.get_connection() as connection:
            for (day, banned), n in count(rows, columns).items():
                connection.execute(
                    "DELETE FROM dbo.Forecast_Filter_Daily WHERE Day = ? AND Kind = ? AND Ban_In_Prompt = ?", day, kind, banned)
                connection.execute(
                    "INSERT INTO dbo.Forecast_Filter_Daily (Day, Kind, Ban_In_Prompt, Answers, Sentences, Caught) VALUES (?, ?, ?, ?, ?, ?)",
                    day, kind, banned, n["answers"], n["sentences"], n["caught"])
                saved += 1
            connection.commit()
    return saved


def main():
    record(everything=True)
    for r in db.fetch_all(
        """SELECT Kind, Ban_In_Prompt, SUM(Answers) AS Answers, SUM(Sentences) AS Sentences, SUM(Caught) AS Caught,
                  MIN(Day) AS First_Day, MAX(Day) AS Last_Day
           FROM dbo.Forecast_Filter_Daily GROUP BY Kind, Ban_In_Prompt ORDER BY Kind, Ban_In_Prompt"""
    ):
        rule = "ban in the instructions" if r["Ban_In_Prompt"] else "before the ban          "
        print(f"{r['Kind']:9} {rule}  {r['Answers']:5} answers  {r['Sentences']:6} sentences  {r['Caught']:4} caught"
              f"  ({1000 * r['Caught'] / max(r['Sentences'], 1):.1f} per 1,000)  {r['First_Day']} to {r['Last_Day']}")


if __name__ == "__main__":
    main()
