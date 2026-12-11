"""Keeps 5-minute QQQ prices, including pre-market and after-hours trading,
in dbo.Market_Prices_Extended - the whole-market yardstick for news about
Nvidia's neighbours (customers, suppliers, rivals).

Why QQQ and not the chip sector: news about AMD, TSMC or Broadcom moves the
chip sector itself (they are part of it), so measuring Nvidia against chip
stocks would subtract exactly the spillover we want to see. Against the wider
market (QQQ, the 100 biggest Nasdaq companies), what's left is how much more
Nvidia moved than stocks in general.

Same table, rules and bar stamping as D:/Python/Backfill_Extended_Prices.py
(bar END on this PC's clock, session pre/regular/post by New York time), read
from Yahoo's chart endpoint, which keeps 5-minute bars for ~60 days. Run by
app.collect_background every 10 minutes; safe to re-run.
"""

import datetime

from . import db
from .collect_volume import _get_json
from .market_hours import NEW_YORK

SYMBOL = "QQQ"
URL = f"https://query1.finance.yahoo.com/v8/finance/chart/{SYMBOL}"
BAR = datetime.timedelta(minutes=5)
SOURCE = "yahoo-5m-ext"


def _session_of(ny_start: datetime.datetime) -> str:
    minutes = ny_start.hour * 60 + ny_start.minute
    if minutes < 9 * 60 + 30:
        return "pre"
    if minutes < 16 * 60:
        return "regular"
    return "post"


def collect_qqq() -> int:
    result = _get_json(URL, {"interval": "5m", "range": "60d", "includePrePost": "true"})["chart"]["result"][0]
    closes = result["indicators"]["quote"][0]["close"]
    now = datetime.datetime.now(datetime.timezone.utc)

    existing = {
        r["Bar_End_Local"]
        for r in db.fetch_all_raw(
            "SELECT Bar_End_Local FROM dbo.Market_Prices_Extended WHERE Asset_Symbol = ?", (SYMBOL,)
        )
    }
    rows = []
    for stamp, close in zip(result["timestamp"], closes):
        start = datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc)
        # Skip the bar still in progress and any odd, non-5-minute stamp.
        if close is None or start.second != 0 or start.minute % 5 != 0 or start + BAR > now:
            continue
        end_local = (start + BAR).astimezone().replace(tzinfo=None)
        if end_local in existing:
            continue
        rows.append((SYMBOL, end_local, round(float(close), 6), _session_of(start.astimezone(NEW_YORK)), SOURCE))

    if rows:
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.fast_executemany = True
            cursor.executemany(
                "INSERT INTO dbo.Market_Prices_Extended "
                "(Asset_Symbol, Bar_End_Local, Price, Session, Source) VALUES (?, ?, ?, ?, ?)",
                rows,
            )
            conn.commit()
    return len(rows)
