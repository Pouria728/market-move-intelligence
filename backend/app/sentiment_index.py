"""Daily news-sentiment index per asset.

Collapses every classified headline of a calendar day into one score between
-100 (all bearish) and +100 (all bullish), weighted by the headline's
importance, so the dashboard can say whether the tone of the news around an
asset is getting better or worse - not just what the latest headline said.
"""

import datetime
from collections import defaultdict
from typing import Optional

from . import db, impact

_DIRECTION = {
    "bullish": 1,
    "positive": 1,
    "bearish": -1,
    "negative": -1,
    "mixed": 0,
    "neutral": 0,
}
_WEIGHT = {"high": 3, "medium": 2, "low": 1}

# A day with fewer headlines than this is too thin to trust on its own.
MIN_HEADLINES = 3

RECENT_DAYS = 3
PRIOR_DAYS = 7
TONE_THRESHOLD = 25
TREND_THRESHOLD = 15
MIN_DAYS_FOR_PRICE_LINK = 10


def _score(weighted_sum: float, weight_total: float) -> Optional[float]:
    if weight_total == 0:
        return None
    return round(weighted_sum / weight_total * 100, 1)


def _tone(score: Optional[float]) -> Optional[str]:
    if score is None:
        return None
    if score >= TONE_THRESHOLD:
        return "Positive"
    if score <= -TONE_THRESHOLD:
        return "Negative"
    return "Mixed"


def _pearson(xs: list[float], ys: list[float]) -> Optional[float]:
    n = len(xs)
    if n < MIN_DAYS_FOR_PRICE_LINK:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x == 0 or var_y == 0:
        return None
    return round(cov / (var_x * var_y) ** 0.5, 2)


def _daily_returns(symbol: str, since: datetime.date) -> dict[datetime.date, float]:
    """Percent change of each day's last price versus the previous day that
    has prices. Weekends are skipped for NVDA, where the feed only repeats
    Friday's close."""
    rows = db.fetch_all_raw(
        """
        SELECT d, Price FROM (
            SELECT CAST(Record_Time AS date) AS d, Price,
                   ROW_NUMBER() OVER (
                       PARTITION BY CAST(Record_Time AS date) ORDER BY Record_Time DESC
                   ) AS rn
            FROM dbo.Market_Prices
            WHERE Asset_Symbol = ? AND Record_Time >= ?
        ) t
        WHERE rn = 1
        ORDER BY d
        """,
        (symbol, since - datetime.timedelta(days=5)),
    )
    returns: dict[datetime.date, float] = {}
    previous: Optional[float] = None
    for row in rows:
        day, price = row["d"], float(row["Price"])
        if symbol == "NVDA" and day.weekday() >= 5:
            continue
        if previous:
            returns[day] = (price - previous) / previous * 100
        previous = price
    return returns


def _price_link(days: list[dict], returns: dict[datetime.date, float]) -> dict:
    """How the day's news tone lines up with price: on the same day, with the
    next day's move (news leading), and with the previous day's move (news
    following). Thin days are left out."""
    solid = {
        datetime.date.fromisoformat(d["Date"]): d["Score"]
        for d in days
        if not d["Low_Data"] and d["Score"] is not None
    }

    def pairs(offset: int) -> tuple[list[float], list[float]]:
        xs, ys = [], []
        ordered = sorted(returns)
        index = {day: i for i, day in enumerate(ordered)}
        for day, score in solid.items():
            if day not in index:
                continue
            target = index[day] + offset
            if 0 <= target < len(ordered):
                xs.append(score)
                ys.append(returns[ordered[target]])
        return xs, ys

    result = {}
    for name, offset in (("Same_Day", 0), ("News_Leads_Price", 1), ("Price_Leads_News", -1)):
        xs, ys = pairs(offset)
        result[name] = {"Correlation": _pearson(xs, ys), "Days": len(xs)}
    return result


def build_sentiment_index(symbol: str, days: int) -> dict:
    today = datetime.date.today()
    since = today - datetime.timedelta(days=days - 1)

    signals = db.fetch_all_raw(
        """
        SELECT CAST(COALESCE(Published_Time, Record_Time) AS date) AS d,
               Sentiment, Importance
        FROM dbo.Market_Signals
        WHERE Asset_Symbol = ?
          AND COALESCE(Published_Time, Record_Time) >= ?
          AND {filter}
        """.format(filter=impact.RELEVANT_SIGNAL_SQL),
        (symbol, since),
    )

    buckets: dict[datetime.date, dict] = defaultdict(
        lambda: {"sum": 0.0, "weight": 0.0, "n": 0, "bullish": 0, "bearish": 0, "other": 0}
    )
    for row in signals:
        direction = _DIRECTION.get((row["Sentiment"] or "").strip().lower())
        if direction is None:
            continue
        weight = _WEIGHT.get((row["Importance"] or "").strip().lower(), 1)
        bucket = buckets[row["d"]]
        bucket["sum"] += direction * weight
        bucket["weight"] += weight
        bucket["n"] += 1
        bucket["bullish" if direction > 0 else "bearish" if direction < 0 else "other"] += 1

    series = [
        {
            "Date": day.isoformat(),
            "Score": _score(b["sum"], b["weight"]),
            "Headlines": b["n"],
            "Bullish": b["bullish"],
            "Bearish": b["bearish"],
            "Mixed_Or_Neutral": b["other"],
            "Low_Data": b["n"] < MIN_HEADLINES,
        }
        for day, b in sorted(buckets.items())
    ]

    def pooled(start: datetime.date, end: datetime.date) -> tuple[Optional[float], int]:
        total, weight, count = 0.0, 0.0, 0
        for day, b in buckets.items():
            if start <= day <= end:
                total += b["sum"]
                weight += b["weight"]
                count += b["n"]
        return (_score(total, weight) if count >= MIN_HEADLINES else None), count

    recent_start = today - datetime.timedelta(days=RECENT_DAYS - 1)
    prior_end = recent_start - datetime.timedelta(days=1)
    prior_start = prior_end - datetime.timedelta(days=PRIOR_DAYS - 1)
    recent_score, recent_count = pooled(recent_start, today)
    prior_score, prior_count = pooled(prior_start, prior_end)

    trend = None
    if recent_score is not None and prior_score is not None:
        change = recent_score - prior_score
        trend = "Improving" if change >= TREND_THRESHOLD else "Worsening" if change <= -TREND_THRESHOLD else "Steady"

    return {
        "Asset_Symbol": symbol,
        "Summary": {
            "Recent_Days": RECENT_DAYS,
            "Recent_Score": recent_score,
            "Recent_Headlines": recent_count,
            "Recent_Tone": _tone(recent_score),
            "Prior_Days": PRIOR_DAYS,
            "Prior_Score": prior_score,
            "Prior_Headlines": prior_count,
            "Prior_Tone": _tone(prior_score),
            "Trend": trend,
        },
        "Price_Link": _price_link(series, _daily_returns(symbol, since)),
        "Days": series,
    }
