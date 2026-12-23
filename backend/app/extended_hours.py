"""Measuring NVDA news that came out while the regular market was closed,
using pre-market (4:00-9:30 New York) and after-hours (16:00-20:00) prices.

Without this, every headline from an evening or weekend was measured from the
same moment (the next 9:30 open), so all of them shared one opening jump -
e.g. 11 bearish weekend headlines were each credited with the +20% jump that
Monday's 8:55 "CEO reinstated" news caused.

Rules:
- News during pre-market / after-hours: measured from the moment it came out,
  like news during the regular session.
- News while nothing trades (20:00-4:00, weekends, holidays): measured from
  the start of the next pre-market session, against the last price before it.
- Benchmark: SMH, a chip-sector fund that also trades in extended hours (the
  SOX index doesn't, so it can't be compared at 8:55 in the morning).
- Only used where Market_Prices_Extended has the prices (filled nightly by
  D:/Python/Backfill_Extended_Prices.py, history from 2026-09-15). Otherwise
  the caller falls back to the regular-hours measurement.

All datetimes are naive local times, the same clock as Market_Prices.
"""

import bisect
import datetime
from typing import Optional

from . import db, market_hours

BENCHMARK_SYMBOL = "SMH"
EXTENDED_OPEN = datetime.time(4, 0)
EXTENDED_CLOSE = datetime.time(20, 0)
BAR = datetime.timedelta(minutes=5)
HOUR = datetime.timedelta(hours=1)
# A price further than this from the moment we need is treated as missing.
MAX_GAP = datetime.timedelta(minutes=30)


class ExtendedSeries:
    """5-minute closing prices, stamped at each bar's end."""

    def __init__(self, symbol: str):
        rows = db.fetch_all_raw(
            """
            SELECT Bar_End_Local, Price
            FROM dbo.Market_Prices_Extended
            WHERE Asset_Symbol = ?
            ORDER BY Bar_End_Local ASC
            """,
            (symbol,),
        )
        self.times = [r["Bar_End_Local"] for r in rows]
        self.prices = [float(r["Price"]) for r in rows]

    def covers(self, start: datetime.datetime, until: datetime.datetime) -> bool:
        return bool(self.times) and self.times[0] <= start and self.times[-1] >= until

    def last_at_or_before(self, moment: datetime.datetime, max_age=None) -> Optional[float]:
        i = bisect.bisect_right(self.times, moment) - 1
        if i < 0:
            return None
        if max_age is not None and moment - self.times[i] > max_age:
            return None
        return self.prices[i]

    def first_at_or_after(self, moment: datetime.datetime, max_wait) -> Optional[float]:
        """Price of the first bar ending at or after `moment`, if it comes
        within `max_wait`."""
        i = bisect.bisect_left(self.times, moment)
        if i >= len(self.times) or self.times[i] - moment > max_wait:
            return None
        return self.prices[i]

    def first_bar_after(self, moment: datetime.datetime) -> Optional[datetime.datetime]:
        i = bisect.bisect_right(self.times, moment)
        return self.times[i] if i < len(self.times) else None


def _session_now(event_time: datetime.datetime) -> Optional[str]:
    """'pre' / 'post' if extended trading is going on at event_time, else
    None (regular session, or nothing trading)."""
    ny = market_hours._to_new_york(event_time)
    if not market_hours.is_trading_day(ny.date()) or market_hours.is_open(event_time):
        return None
    if EXTENDED_OPEN <= ny.time() < market_hours.SESSION_OPEN:
        return "pre"
    if market_hours.SESSION_CLOSE <= ny.time() < EXTENDED_CLOSE:
        return "post"
    return None


def _next_trading_day_same_time(start: datetime.datetime) -> datetime.datetime:
    """One trading day later at the same New York time, kept inside the
    4:00-20:00 extended day."""
    ny = market_hours._to_new_york(start)
    day = ny.date() + datetime.timedelta(days=1)
    while not market_hours.is_trading_day(day):
        day += datetime.timedelta(days=1)
    target_time = min(max(ny.time(), EXTENDED_OPEN), EXTENDED_CLOSE)
    target = datetime.datetime.combine(day, target_time, market_hours.NEW_YORK)
    return market_hours._to_local(target)


def plan(series: ExtendedSeries, event_time: datetime.datetime) -> Optional[dict]:
    """How to measure a headline with extended-hours prices, or None when it
    should use the regular-hours method (regular-session news, or no
    extended prices stored for that time yet)."""
    if market_hours.is_open(event_time):
        return None

    session = _session_now(event_time)
    if session:
        start = event_time
        baseline_cutoff, baseline_max_age = event_time, MAX_GAP
    else:
        first_bar_end = series.first_bar_after(event_time)
        if first_bar_end is None:
            return None
        start = first_bar_end - BAR
        if _session_now(start) != "pre" and not market_hours.is_open(start):
            return None
        session = "closed"
        # Last trade before the news - normally the previous evening's
        # after-hours close. Allow a long weekend, not more.
        baseline_cutoff, baseline_max_age = event_time, datetime.timedelta(days=5)

    targets = {1: start + HOUR, 24: _next_trading_day_same_time(start)}
    if not series.covers(start, targets[1]):
        return None

    return {
        "start": start,
        "session": session,
        "baseline_cutoff": baseline_cutoff,
        "baseline_max_age": baseline_max_age,
        "targets": targets,
    }


def measure(series: ExtendedSeries, measurement: dict, now: datetime.datetime) -> dict:
    """Before / +1h / +1 trading day prices for one series under a plan."""
    before = series.last_at_or_before(measurement["baseline_cutoff"], measurement["baseline_max_age"])
    after = {}
    for hours, target in measurement["targets"].items():
        if target > now or not series.covers(measurement["start"], target):
            after[hours] = None
        else:
            # When the target is a session start (e.g. 4:00 next morning), the
            # last bar before it is the previous evening's - use the session's
            # first bar instead. Thinly traded series (the SMH chip fund) often
            # print nothing for the first half hour of pre-market, so wait up
            # to MAX_GAP for it rather than dropping the benchmark and leaving
            # the headline judged on Nvidia's raw move.
            after[hours] = series.last_at_or_before(target, MAX_GAP)
            if after[hours] is None:
                after[hours] = series.first_at_or_after(target, MAX_GAP)
    return {"before": before, 1: after[1], 24: after[24]}
