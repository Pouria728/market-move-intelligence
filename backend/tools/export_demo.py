"""Write the data file behind the public demo (GitHub Pages).

    cd backend
    python -m tools.export_demo        # needs the backend running

The demo is a dated snapshot: the site reads public/demo/*.json instead of the
API, so it needs no database and no server.

Only what may be shown publicly goes in. Every field is on an ALLOW list; a new
field in the API stays out until someone adds it here on purpose. Left out
because the source's terms do not allow (or do not clearly allow) public
display - see docs/PRODUCT.md:

  - headline text (publishers, Google News)      -> publisher name + link
  - price levels, volumes, index values
    (Yahoo Finance, CoinGecko, Binance)          -> our own computed % moves
  - Stocktwits readings                          -> nothing
  - AI-written text (Gemini free tier)           -> only the one-word call that
                                                    the track record grades
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = os.getenv("DEMO_API", "http://127.0.0.1:5146")
OUT = Path(__file__).resolve().parents[2] / "public" / "demo"
SYMBOLS = ("BTC", "NVDA")
NEWEST_HEADLINES = 300

ANY = object()  # the whole value, as is


def keep(value, spec):
    """The parts of `value` that `spec` allows; everything else is dropped."""
    if spec is ANY:
        return value
    if isinstance(spec, list):
        return [keep(item, spec[0]) for item in value or []]
    if value is None:
        return None
    return {key: keep(value[key], sub) for key, sub in spec.items() if key in value}


def fields(names):
    return {name: ANY for name in names.split()}


HEADLINE = fields(
    "Signal_ID Source_Name Source_URL Event_Time Measured_From Category Sentiment Importance "
    "Change_1h_Percent Change_24h_Percent Raw_Change_1h_Percent Raw_Change_24h_Percent "
    "Benchmark_Symbol Benchmark_Used_1h Benchmark_Used_24h Benchmark_Change_1h_Percent Benchmark_Change_24h_Percent "
    "Threshold_1h_Percent Threshold_24h_Percent Measured_Session Later_News_In_Day Later_News_In_Hour "
    "Closed_Market_Mixed Outcome Same_Move_Headlines"
)
TRACK_RECORD = {
    **fields(
        "Total_Signals Market_Moves Decisive_Moves Confirmed Against_Call Inconclusive Too_Early No_Price_Data "
        "Confirmed_Percent Against_Call_Percent Inconclusive_Percent Directional_Accuracy_Percent "
        "Signal_Directional_Accuracy_Percent Calibration_Error_Percent"
    ),
    "Confidence_Breakdown": [fields("Label Signal_Count Decisive_Count Accuracy_Percent Avg_Confidence_Percent")],
    "Baseline": fields(
        "Decisive Went_Up Went_Down Guess Guess_Right Guess_Accuracy_Percent AI_Right AI_Wins_When_Different "
        "AI_Losses_When_Different Verdict"
    ),
}
KIND = fields("Category Headlines Moves Enough Typical_Move_Percent Clear_Moves Clear_Move_Percent Standout")
EVENT_HISTORY = {
    **fields("cases verdict typicalMovePercent ordinaryDayPercent aboveOrdinary"),
    "last": [fields("time changePercent")],
}
FEAR_GREED = {
    **fields(
        "Available Value Label As_Of_UTC Yesterday Week_Ago Month_Ago Lowest_In_Days Highest_In_Days Range_Days Source"
    ),
    "History": [fields("Days_Ago Value Label Date")],
    "Range_Low": fields("Value Label Date"),
    "Range_High": fields("Value Label Date"),
}
FORECAST = fields("revenue plusMinusPercent grossMarginLow grossMarginHigh extraWeek givenOn url label growthYearPercent")
FUNDAMENTALS = {
    **fields("symbol forecastsAvailable source sourceUrl checkedAt notIncluded"),
    "nextForecast": FORECAST,
    "quarters": [
        {
            **fields(
                "end label fiscalYear quarter filed form revenue growthYearPercent growthQuarterPercent "
                "grossMarginPercent netIncome netMarginPercent eps"
            ),
            "forecast": FORECAST,
            "versusForecast": fields("verdict differencePercent"),
        }
    ],
    "earningsReactions": EVENT_HISTORY,
    "cloudSpending": {
        **fields("companies source"),
        "quarters": [fields("label year quarter total byCompany growthYearPercent")],
    },
    "tsmcMonthly": {
        **fields("source"),
        "months": [
            fields("month label revenueBillionTwd changeMonthPercent changeYearPercent yearToDateChangePercent url filed")
        ],
    },
}
METHOD = {
    **fields("Significance_Z Same_Move_Window_Minutes Max_Price_Gap_Minutes"),
    "Assets": [
        {
            **fields(
                "Symbol Name Peers Peers_Outside_Session Session_Traded Threshold_1h_Percent Threshold_24h_Percent "
                "Calm_Threshold_24h_Percent Prices_Since News_Since Peers_Since Headlines Price_Moves Clear_Moves "
                "Right Wrong Inconclusive Accuracy_Percent Confidence_Gap_Percent"
            ),
            "Baseline": TRACK_RECORD["Baseline"],
        }
    ],
}

SHARED = {
    "/api/dashboard/overview": [fields("Asset_Symbol Asset_Name Current_Price_Time Change_24h_Percent")],
    "/api/glossary": {"terms": [fields("term match explain")]},
    "/api/events/upcoming": {
        "events": [
            {
                **fields("kind title time estimated whatItIs source sourceUrl"),
                "history": {"BTC": EVENT_HISTORY, "NVDA": EVENT_HISTORY},
            }
        ]
    },
    "/api/method": METHOD,
}
PER_ASSET = {
    "news-impact": [HEADLINE],
    "weekly-highlights": [HEADLINE],
    "track-record": TRACK_RECORD,
    "mood-track-record": TRACK_RECORD,
    "news-types": {
        **fields("Benchmark Threshold_Percent Min_Moves Moves Clear_Moves Clear_Move_Percent Typical_Move_Percent"),
        "Kinds": [KIND],
    },
    "today-check": {
        **fields("Available Category Today_Count Today_Total Benchmark Overall_Clear_Percent"),
        "History": KIND,
    },
    "week-breakdown": fields(
        "symbol available start end ownName ownPercent groupPercent marketPercent names layers mainDriver"
    ),
    "crowd-mood": {"Fear_Greed": FEAR_GREED},
    "fundamentals": FUNDAMENTALS,
}
ONLY_FOR = {"crowd-mood": "BTC", "fundamentals": "NVDA"}


def pick_headlines(rows):
    """The newest ones, plus every one that clearly moved the price - so all
    the cases behind the track record can be looked up."""
    return [row for i, row in enumerate(rows) if i < NEWEST_HEADLINES or row.get("Outcome") in ("Confirmed", "Against Call")]


def clean_headlines(rows):
    cleaned = keep(rows, [HEADLINE])
    for row in cleaned:
        row["Headline_Left_Out"] = True
        if not str(row.get("Source_URL") or "").startswith(("https://", "http://")):
            row["Source_URL"] = None
    return cleaned


def build(fetch):
    """{file name: content}, from a function that answers an API path."""
    main = {path: keep(fetch(path), spec) for path, spec in SHARED.items()}
    files = {}
    for symbol in SYMBOLS:
        for name, spec in PER_ASSET.items():
            if ONLY_FOR.get(name, symbol) != symbol:
                continue
            path = f"/api/assets/{symbol}/{name}"
            if name == "news-impact":
                rows = fetch(f"{path}?limit=10000")
                files[f"news-{symbol}.json"] = {
                    "onRecord": len(rows),
                    "rows": clean_headlines(pick_headlines(rows)),
                }
            elif name == "weekly-highlights":
                main[path] = clean_headlines(fetch(path))
            else:
                main[path] = keep(fetch(path), spec)
    files["snapshot.json"] = {
        "takenAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "answers": main,
    }
    return files


def _fetch(path):
    with urllib.request.urlopen(API + path, timeout=120) as response:
        return json.load(response)


def main():
    files = build(_fetch)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        text = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text) / 1024:.0f} KB")


if __name__ == "__main__":
    sys.exit(main())
