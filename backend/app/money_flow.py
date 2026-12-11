"""Who is trading right now: how busy trading is versus normal, and for BTC
whether buyers or sellers are doing more of it.

Everything is compared with the asset's own recent history, never with a
fixed number - "54% of trades were buys" means nothing until you know BTC
normally sits at 49-51%. So each reading is ranked against the same window
on each of the previous BASELINE_DAYS days:

- BTC trades around the clock: the last 24 hours versus the 24 hours ending
  at the same time on earlier days. Binance's taker-buy volume splits it
  into people buying at the market price versus selling at it.
- NVDA: today's regular session so far versus the same stretch of earlier
  sessions (or, while the market is closed, the last full session versus
  earlier full sessions). Free data has no buy/sell split for stocks, so
  the reading combines how busy trading was with which way the price went
  - the standard "volume confirms the move" read.

Data comes from dbo.Market_Volume (5-minute bars, collect_volume.py). The
API refreshes those bars itself when they are stale, so the reading is
current whenever someone is looking, with no separate scheduled task.
"""

import datetime
import logging
import statistics
import threading

from typing import Optional

from . import collect_volume, db, market_hours
from .volume_reaction import UTC

BAR = datetime.timedelta(minutes=5)
BASELINE_DAYS = 20
MIN_BASELINE_DAYS = 10
SEARCH_DAYS = 40
# A window missing more than a tenth of its bars isn't comparable.
MIN_COVERAGE = 0.9
# The latest bar has to be this recent for BTC to call it "right now".
BTC_FRESH_WITHIN = datetime.timedelta(minutes=30)
# NVDA "today so far" needs at least this much of the session traded.
MIN_SESSION_SO_FAR = datetime.timedelta(minutes=30)
# Below this, the session's price change counts as flat.
FLAT_PRICE_PERCENT = 0.5

# Rank of the current reading among the baseline days (share of earlier
# days it beats). Ranks, not raw ratios, so a naturally steady number like
# BTC's buy share and a jumpy one like volume are read on the same scale.
MUCH_ABOVE = 0.9
ABOVE = 0.7
BELOW = 0.3
MUCH_BELOW = 0.1
# Only worth saying "the busiest in N days" when it's been a while.
MIN_BUSIEST_DAYS = 7

_REFRESH_EVERY = datetime.timedelta(minutes=5)
_REFRESH_WAIT_SECONDS = 8
_refresh_lock = threading.Lock()
_last_refresh_at: Optional[datetime.datetime] = None


def refresh_if_stale() -> None:
    """Pull any new 5-minute bars, at most once every few minutes. Waits a
    few seconds for it so the reading below is current; if the sources are
    slow the reading uses what is already stored and the pull finishes in
    the background."""
    global _last_refresh_at
    now = datetime.datetime.now()
    if _last_refresh_at and now - _last_refresh_at < _REFRESH_EVERY:
        return
    if not _refresh_lock.acquire(blocking=False):
        return  # another request is already refreshing
    _last_refresh_at = now

    def run():
        try:
            for name, collect in (("BTC", collect_volume.collect_btc), ("NVDA", collect_volume.collect_nvda)):
                try:
                    collect()
                except Exception:
                    logging.getLogger(__name__).exception("%s volume refresh failed", name)
        finally:
            _refresh_lock.release()

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(_REFRESH_WAIT_SECONDS)


def _rank(value: float, baseline: list[float]) -> float:
    return sum(1 for b in baseline if b < value) / len(baseline)


def _band(rank: float) -> str:
    if rank >= MUCH_ABOVE:
        return "much_above"
    if rank >= ABOVE:
        return "above"
    if rank <= MUCH_BELOW:
        return "much_below"
    if rank <= BELOW:
        return "below"
    return "normal"


class _Bars:
    def __init__(self, symbol: str, since_utc: datetime.datetime):
        rows = db.fetch_all_raw(
            """
            SELECT Bar_Time_UTC, Volume, Buy_Volume
            FROM dbo.Market_Volume
            WHERE Asset_Symbol = ? AND Interval_Minutes = 5 AND Bar_Time_UTC >= ?
            """,
            (symbol, since_utc),
        )
        self.volume = {r["Bar_Time_UTC"]: float(r["Volume"]) for r in rows}
        self.buy = {r["Bar_Time_UTC"]: float(r["Buy_Volume"]) for r in rows if r["Buy_Volume"] is not None}
        self.latest = max(self.volume) if self.volume else None

    def window(self, start_utc: datetime.datetime, end_utc: datetime.datetime) -> Optional[tuple[float, Optional[float]]]:
        """(total volume scaled up for any missing bars, buy share) for bars
        opening in [start, end); None if too many bars are missing."""
        expected = int((end_utc - start_utc) / BAR)
        if expected <= 0:
            return None
        times = [start_utc + i * BAR for i in range(expected)]
        present = [t for t in times if t in self.volume]
        if len(present) < expected * MIN_COVERAGE:
            return None
        raw_total = sum(self.volume[t] for t in present)
        if raw_total <= 0:
            return None
        with_buy = [t for t in present if t in self.buy]
        buy_share = sum(self.buy[t] for t in with_buy) / raw_total if len(with_buy) == len(present) else None
        return raw_total * expected / len(present), buy_share


def _activity(current: float, baseline: list[float], days_back_order: list[float]) -> dict:
    typical = statistics.median(baseline)
    busiest_in = 0
    for earlier in days_back_order:  # most recent first
        if earlier >= current:
            break
        busiest_in += 1
    rank = _rank(current, baseline)
    return {
        "Current_Volume": round(current, 2),
        "Typical_Volume": round(typical, 2),
        "Activity_Ratio": round(current / typical, 2) if typical > 0 else None,
        "Activity_Level": _band(rank),
        "Busiest_In_Days": busiest_in if busiest_in >= MIN_BUSIEST_DAYS else None,
        "Busiest_Is_Whole_History": busiest_in == len(days_back_order),
    }


def _btc() -> dict:
    now_utc = datetime.datetime.now(UTC).replace(tzinfo=None)
    bars = _Bars("BTC", now_utc - datetime.timedelta(days=SEARCH_DAYS + 2))
    if bars.latest is None:
        return {"Available": False, "Reason": "no_data"}
    end = bars.latest + BAR
    if now_utc - end > BTC_FRESH_WITHIN:
        return {"Available": False, "Reason": "stale", "Last_Bar_UTC": end}

    span = datetime.timedelta(hours=24)
    current = bars.window(end - span, end)
    if current is None:
        return {"Available": False, "Reason": "gaps"}

    earlier = []
    for days in range(1, SEARCH_DAYS + 1):
        shift = datetime.timedelta(days=days)
        reading = bars.window(end - span - shift, end - shift)
        if reading is not None:
            earlier.append(reading)
            if len(earlier) == BASELINE_DAYS:
                break
    if len(earlier) < MIN_BASELINE_DAYS:
        return {"Available": False, "Reason": "short_history"}

    volumes = [e[0] for e in earlier]
    result = {
        "Available": True,
        "Window": "last_24h",
        "Window_End_UTC": end,
        "Baseline_Days": len(earlier),
        "Source": "Binance BTC/USDT, 5-minute trades",
        **_activity(current[0], volumes, volumes),
        "Buy_Share_Percent": None,
        "Usual_Buy_Share_Percent": None,
        "Buy_Side": None,
        "Price_Change_Percent": None,
    }

    # The price over the same 24 hours, so a reading like "more selling"
    # can say so plainly when the price went up anyway.
    end_local = end.replace(tzinfo=UTC).astimezone().replace(tzinfo=None)
    start_price = _price_at_or_before("BTC", end_local - span)
    end_price = _price_at_or_before("BTC", end_local)
    if start_price and end_price:
        change = round((end_price / start_price - 1) * 100, 2)
        result["Price_Change_Percent"] = change
        result["Price_Direction"] = "flat" if abs(change) < FLAT_PRICE_PERCENT else ("up" if change > 0 else "down")

    shares = [e[1] for e in earlier if e[1] is not None]
    if current[1] is not None and len(shares) >= MIN_BASELINE_DAYS:
        result["Buy_Share_Percent"] = round(current[1] * 100, 1)
        result["Usual_Buy_Share_Percent"] = round(statistics.median(shares) * 100, 1)
        result["Buy_Side"] = _band(_rank(current[1], shares))
    return result


def _local_to_utc(local_dt: datetime.datetime) -> datetime.datetime:
    return local_dt.astimezone().astimezone(UTC).replace(tzinfo=None)


def _ny_to_utc(ny_dt: datetime.datetime) -> datetime.datetime:
    return ny_dt.astimezone(UTC).replace(tzinfo=None)


def _price_at_or_before(symbol: str, local_dt: datetime.datetime) -> Optional[float]:
    row = db.fetch_one(
        """
        SELECT TOP 1 Price FROM dbo.Market_Prices
        WHERE Asset_Symbol = ? AND Record_Time <= ? AND Record_Time >= DATEADD(day, -6, ?)
        ORDER BY Record_Time DESC
        """,
        (symbol, local_dt, local_dt),
    )
    return float(row["Price"]) if row and row.get("Price") is not None else None


def _nvda() -> dict:
    now_local = datetime.datetime.now()
    bars = _Bars("NVDA", datetime.datetime.now(UTC).replace(tzinfo=None) - datetime.timedelta(days=SEARCH_DAYS * 1.6))
    if bars.latest is None:
        return {"Available": False, "Reason": "no_data"}

    market_open = market_hours.is_open(now_local)
    if market_open:
        session_day = market_hours._to_new_york(now_local).date()
        open_ny, _ = market_hours._session(session_day)
        end_utc = bars.latest + BAR
        if _ny_to_utc(open_ny) > bars.latest:
            return {"Available": False, "Reason": "session_just_opened"}
        if end_utc - _ny_to_utc(open_ny) < MIN_SESSION_SO_FAR:
            return {"Available": False, "Reason": "session_just_opened"}
        elapsed = end_utc - _ny_to_utc(open_ny)
        window_kind = "session_so_far"
    else:
        close_local = market_hours.previous_close(now_local)
        session_day = market_hours._to_new_york(close_local).date()
        open_ny, close_ny = market_hours._session(session_day)
        elapsed = close_ny - open_ny
        window_kind = "last_session"

    def session_window(day: datetime.date):
        start_ny, close_ny = market_hours._session(day)
        stop_ny = min(start_ny + elapsed, close_ny)
        # An early-close day can't be compared with a full one.
        if stop_ny - start_ny < elapsed:
            return None
        return bars.window(_ny_to_utc(start_ny), _ny_to_utc(stop_ny))

    current = session_window(session_day)
    if current is None:
        return {"Available": False, "Reason": "gaps"}

    earlier = []
    day = session_day
    for _ in range(int(SEARCH_DAYS * 1.6)):
        day -= datetime.timedelta(days=1)
        if not market_hours.is_trading_day(day):
            continue
        reading = session_window(day)
        if reading is not None:
            earlier.append(reading[0])
            if len(earlier) == BASELINE_DAYS:
                break
    if len(earlier) < MIN_BASELINE_DAYS:
        return {"Available": False, "Reason": "short_history"}

    # The session's move: from the previous session's close to the latest
    # price inside this window - the usual "today's change" for a stock.
    start_local = market_hours._to_local(open_ny)
    window_end_local = now_local if market_open else market_hours._to_local(open_ny + elapsed)
    previous_close_price = _price_at_or_before("NVDA", market_hours.previous_close(start_local))
    latest_price = _price_at_or_before("NVDA", window_end_local)
    change = None
    if previous_close_price and latest_price:
        change = round((latest_price / previous_close_price - 1) * 100, 2)

    return {
        "Available": True,
        "Window": window_kind,
        "Session_Date": session_day.isoformat(),
        "Baseline_Days": len(earlier),
        "Source": "Yahoo Finance, regular-session 5-minute trades",
        **_activity(current[0], earlier, earlier),
        "Buy_Share_Percent": None,
        "Usual_Buy_Share_Percent": None,
        "Buy_Side": None,
        "Price_Change_Percent": change,
        "Price_Direction": None if change is None else (
            "flat" if abs(change) < FLAT_PRICE_PERCENT else ("up" if change > 0 else "down")
        ),
    }


def build_money_flow(symbol: str) -> dict:
    refresh_if_stale()
    reading = _btc() if symbol == "BTC" else _nvda()
    return {"Asset_Symbol": symbol, **reading}
