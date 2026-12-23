"""Fills the benchmark prices (Macro_Indicators) for the months before they
were first recorded, so the oldest headlines can be judged against their
peers too instead of on the asset's raw move.

Prices for BTC and NVDA go back to 2026-05-21 and news to June, but ETH /
QQQ / SOX only to late August: every June-August headline was judged on its
raw move, i.e. with the whole market's swing still in it.

Sources (free, no key):
  ETH  - Binance ETHUSDT 5-minute candles (full history)       Source 'binance-5m-hist'
  QQQ  - Yahoo hourly bars (5-minute bars only reach 60 days)   Source 'yahoo-1h-hist'
  SOX  - Yahoo hourly bars of the ^SOX index                    Source 'yahoo-1h-hist'

Each bar's close is stamped at the moment the bar ends, on this PC's local
clock - the same convention as D:/Python/Backfill_Prices.py - so a point at
10:30 is the price at 10:30, not the opening price of the 10:30 bar. Hourly
points are only precise to the hour, so impact.py uses them for the 1-day
reading only (see HOURLY_SOURCES there).

Only fills the stretch before each symbol's first recorded price and never
touches existing rows. Undo with:
    DELETE FROM Macro_Indicators WHERE Source IN ('binance-5m-hist', 'yahoo-1h-hist')

Run from backend/:
    .venv/Scripts/python.exe -m tools.backfill_benchmark_history --dry-run
    .venv/Scripts/python.exe -m tools.backfill_benchmark_history
"""

import datetime
import sys
import urllib.parse

from app import db
from app.collect_volume import _get_binance, _get_json

FIVE_MIN = datetime.timedelta(minutes=5)
HOUR = datetime.timedelta(hours=1)
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
YAHOO_TICKERS = {"QQQ": "QQQ", "SOX": "^SOX"}


def to_local(utc: datetime.datetime) -> datetime.datetime:
    return utc.replace(tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None)


def eth_points(start_local: datetime.datetime, end_local: datetime.datetime) -> list[tuple]:
    start_utc = start_local.astimezone().astimezone(datetime.timezone.utc)
    end_utc = end_local.astimezone().astimezone(datetime.timezone.utc)
    cursor = int(start_utc.timestamp() * 1000)
    end_ms = int(end_utc.timestamp() * 1000)
    points = []
    while cursor < end_ms:
        klines = _get_binance({"symbol": "ETHUSDT", "interval": "5m", "startTime": cursor, "limit": 1000})
        if not klines:
            break
        for k in klines:
            opened = datetime.datetime.fromtimestamp(k[0] / 1000, datetime.timezone.utc).replace(tzinfo=None)
            end = to_local(opened + FIVE_MIN)
            if end <= end_local:
                points.append((end, round(float(k[4]), 4)))
        cursor = klines[-1][0] + 5 * 60 * 1000
        if len(klines) < 1000:
            break
    return points


def yahoo_hourly_points(ticker: str, start_local: datetime.datetime, end_local: datetime.datetime) -> list[tuple]:
    params = {
        "interval": "60m",
        "period1": int(start_local.astimezone().timestamp()),
        "period2": int(end_local.astimezone().timestamp()),
        "includePrePost": "false",
    }
    result = _get_json(YAHOO + urllib.parse.quote(ticker), params)["chart"]["result"][0]
    stamps = result.get("timestamp") or []
    closes = result["indicators"]["quote"][0]["close"]
    starts = [datetime.datetime.fromtimestamp(s, datetime.timezone.utc).replace(tzinfo=None) for s in stamps]
    points = []
    for i, (start, close) in enumerate(zip(starts, closes)):
        if close is None or close <= 0:
            continue
        end = start + HOUR
        # Hourly stock bars start at :30, so the day's last one (15:30-16:00)
        # is cut short by the closing bell.
        nxt = starts[i + 1] if i + 1 < len(starts) else None
        if nxt is not None and nxt.date() == start.date():
            end = min(end, nxt)
        elif start.minute == 30:
            end = start + datetime.timedelta(minutes=30)
        end = to_local(end)
        if start_local <= end <= end_local:
            points.append((end, round(float(close), 4)))
    return points


def main() -> None:
    dry_run = "--dry-run" in sys.argv
    first_price = db.fetch_all_raw("SELECT MIN(Record_Time) AS t FROM dbo.Market_Prices")[0]["t"]
    start = first_price - datetime.timedelta(days=2)

    for symbol in ("ETH", "QQQ", "SOX"):
        first = db.fetch_all_raw(
            "SELECT MIN(Record_Time) AS t FROM dbo.Macro_Indicators WHERE Indicator_Symbol = ?", (symbol,)
        )[0]["t"]
        end = first - datetime.timedelta(minutes=1)
        if end <= start:
            print(f"{symbol}: nothing to fill (first price {first})")
            continue
        if symbol == "ETH":
            points, source = eth_points(start, end), "binance-5m-hist"
        else:
            points, source = yahoo_hourly_points(YAHOO_TICKERS[symbol], start, end), "yahoo-1h-hist"
        points = sorted(set(points))
        span = f"{points[0][0]:%Y-%m-%d %H:%M} .. {points[-1][0]:%Y-%m-%d %H:%M}" if points else "-"
        print(f"{symbol}: {len(points)} points from {source}, {span} (first recorded price {first:%Y-%m-%d %H:%M})"
              + (" - dry run" if dry_run else ""))
        if points and not dry_run:
            with db.get_connection() as conn:
                cur = conn.cursor()
                cur.fast_executemany = True
                cur.executemany(
                    "INSERT INTO dbo.Macro_Indicators (Indicator_Symbol, Value, Record_Time, Source) VALUES (?, ?, ?, ?)",
                    [(symbol, price, when, source) for when, price in points],
                )
                conn.commit()


if __name__ == "__main__":
    main()
