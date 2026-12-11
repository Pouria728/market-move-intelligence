"""How much trading a headline triggered, relative to a normal hour.

Price change alone can't tell "nobody cared" apart from "lots of people
reacted but disagreed". This compares the volume traded in the hour after a
headline with the typical volume for that same hour of the day over the
previous weeks (dbo.Market_Volume, filled by collect_volume.py).
"""

import datetime
import statistics
from typing import Optional
from zoneinfo import ZoneInfo

from . import db

BAR = datetime.timedelta(minutes=5)
BARS_PER_WINDOW = 12
# A window missing more than this many bars (e.g. news in the session's last
# minutes) isn't a comparable hour.
MIN_BARS = 10
BASELINE_DAYS = 20
MIN_BASELINE_DAYS = 10
BASELINE_SEARCH_DAYS = 45
NEW_YORK = ZoneInfo("America/New_York")
UTC = datetime.timezone.utc

# Cut-offs taken from ~1,500 random non-news hours per asset (Oct-Nov 2026):
# for both BTC and NVDA about a quarter of ordinary hours exceed 1.5x and
# roughly one in fifteen exceed 2.5x.
VERY_HIGH_RATIO = 2.5
HIGH_RATIO = 1.5
LOW_RATIO = 0.6


def volume_level(ratio: Optional[float]) -> Optional[str]:
    if ratio is None:
        return None
    if ratio >= VERY_HIGH_RATIO:
        return "Very High"
    if ratio >= HIGH_RATIO:
        return "High"
    if ratio <= LOW_RATIO:
        return "Low"
    return "Normal"


def local_to_utc(local_dt: datetime.datetime) -> datetime.datetime:
    # Naive datetimes here are the machine's local clock, like SQL Server's.
    return local_dt.astimezone().astimezone(UTC).replace(tzinfo=None)


def _floor_to_bar(moment: datetime.datetime) -> datetime.datetime:
    return moment - datetime.timedelta(
        minutes=moment.minute % 5, seconds=moment.second, microseconds=moment.microsecond
    )


class VolumeHistory:
    def __init__(self, symbol: str, since_utc: datetime.datetime, session_traded: bool):
        rows = db.fetch_all_raw(
            """
            SELECT Bar_Time_UTC, Volume, Buy_Volume
            FROM dbo.Market_Volume
            WHERE Asset_Symbol = ? AND Interval_Minutes = 5 AND Bar_Time_UTC >= ?
            """,
            (symbol, since_utc - datetime.timedelta(days=BASELINE_SEARCH_DAYS + 1)),
        )
        self._volume = {r["Bar_Time_UTC"]: float(r["Volume"]) for r in rows}
        self._buy = {r["Bar_Time_UTC"]: float(r["Buy_Volume"]) for r in rows if r["Buy_Volume"] is not None}
        self._session_traded = session_traded

    def _window(self, start_utc: datetime.datetime) -> Optional[tuple[float, Optional[float]]]:
        times = [start_utc + i * BAR for i in range(BARS_PER_WINDOW)]
        present = [t for t in times if t in self._volume]
        if len(present) < MIN_BARS:
            return None
        total = sum(self._volume[t] for t in present) * BARS_PER_WINDOW / len(present)
        buys = [self._buy[t] for t in present if t in self._buy]
        buy_share = sum(buys) / sum(self._volume[t] for t in present) if len(buys) == len(present) and total else None
        return total, buy_share

    def _days_back(self, start_utc: datetime.datetime, days: int) -> datetime.datetime:
        if not self._session_traded:
            return start_utc - datetime.timedelta(days=days)
        # Stocks: keep the same New York wall-clock time, so a daylight-saving
        # switch doesn't compare the open against a mid-morning hour.
        ny = start_utc.replace(tzinfo=UTC).astimezone(NEW_YORK)
        shifted = datetime.datetime.combine(ny.date() - datetime.timedelta(days=days), ny.time(), NEW_YORK)
        return shifted.astimezone(UTC).replace(tzinfo=None)

    def reaction(self, start_local: datetime.datetime) -> dict:
        """Volume in the hour from `start_local` versus the median of the same
        hour on the previous BASELINE_DAYS days that have data."""
        start_utc = _floor_to_bar(local_to_utc(start_local))
        empty = {"Volume_Ratio": None, "Buy_Share_Percent": None}

        window = self._window(start_utc)
        if window is None:
            return empty

        baseline = []
        for days in range(1, BASELINE_SEARCH_DAYS + 1):
            earlier = self._window(self._days_back(start_utc, days))
            if earlier is not None:
                baseline.append(earlier[0])
                if len(baseline) == BASELINE_DAYS:
                    break
        if len(baseline) < MIN_BASELINE_DAYS:
            return empty

        typical = statistics.median(baseline)
        if typical <= 0:
            return empty

        total, buy_share = window
        return {
            "Volume_Ratio": round(total / typical, 2),
            "Buy_Share_Percent": round(buy_share * 100, 1) if buy_share is not None else None,
        }
