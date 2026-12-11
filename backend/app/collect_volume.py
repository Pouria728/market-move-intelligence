"""Fills dbo.Market_Volume with 5-minute traded volume.

BTC comes from Binance's public klines (full history, includes taker-buy
volume). NVDA comes from Yahoo Finance's chart endpoint, which only serves
5-minute bars for roughly the last 60 days - so this has to run regularly
to keep NVDA's history from developing gaps.

Run from the backend folder:  python -m app.collect_volume
Safe to re-run: only bars newer than what is already stored are inserted.
"""

import datetime
import json
import logging
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import db

LOG_FILE = Path(__file__).resolve().parent.parent / "collect_volume.log"
INTERVAL_MINUTES = 5
BTC_HISTORY_START = datetime.datetime(2026, 6, 1)
# data-api.binance.vision is Binance's official market-data-only mirror; it
# stays reachable on networks that filter the main api.binance.com host.
BINANCE_URLS = (
    "https://api.binance.com/api/v3/klines",
    "https://data-api.binance.vision/api/v3/klines",
)
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/NVDA"


def _get_json(url: str, params: dict):
    request = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _from_epoch(seconds: float) -> datetime.datetime:
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).replace(tzinfo=None)


def _epoch_ms(moment: datetime.datetime) -> int:
    return int(moment.replace(tzinfo=datetime.timezone.utc).timestamp() * 1000)


def _latest_bar(symbol: str):
    row = db.fetch_all_raw(
        "SELECT MAX(Bar_Time_UTC) AS latest FROM dbo.Market_Volume WHERE Asset_Symbol = ? AND Interval_Minutes = ?",
        (symbol, INTERVAL_MINUTES),
    )
    return row[0]["latest"]


def _insert(rows: list[tuple]) -> None:
    if not rows:
        return
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.fast_executemany = True
        cursor.executemany(
            """
            INSERT INTO dbo.Market_Volume
                (Asset_Symbol, Bar_Time_UTC, Interval_Minutes, Volume, Buy_Volume, Trade_Count, Source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()


def _get_binance(params: dict):
    last_error = None
    for url in BINANCE_URLS:
        try:
            return _get_json(url, params)
        except OSError as error:  # URLError, connection reset, timeout
            last_error = error
    raise last_error


def collect_btc() -> int:
    bar = datetime.timedelta(minutes=INTERVAL_MINUTES)
    latest = _latest_bar("BTC")
    start = latest + bar if latest else BTC_HISTORY_START
    inserted = 0

    while True:
        klines = _get_binance(
            {"symbol": "BTCUSDT", "interval": "5m", "startTime": _epoch_ms(start), "limit": 1000},
        )
        now = _utc_now()
        rows = []
        for k in klines:
            opened = _from_epoch(k[0] / 1000)
            if opened + bar > now:  # still-forming bar
                continue
            rows.append(("BTC", opened, INTERVAL_MINUTES, str(k[5]), str(k[9]), int(k[8]), "binance"))
        _insert(rows)
        inserted += len(rows)
        if len(klines) < 1000:
            return inserted
        start = _from_epoch(klines[-1][0] / 1000) + bar
        time.sleep(0.25)


def collect_nvda() -> int:
    bar = datetime.timedelta(minutes=INTERVAL_MINUTES)
    latest = _latest_bar("NVDA")
    result = _get_json(YAHOO_URL, {"interval": "5m", "range": "60d"})["chart"]["result"][0]
    volumes = result["indicators"]["quote"][0]["volume"]
    now = _utc_now()

    rows = []
    for stamp, volume in zip(result["timestamp"], volumes):
        opened = _from_epoch(stamp)
        if volume is None or opened + bar > now:
            continue
        if latest and opened <= latest:
            continue
        rows.append(("NVDA", opened, INTERVAL_MINUTES, str(volume), None, None, "yahoo"))
    _insert(rows)
    return len(rows)


def main() -> int:
    # Runs unattended from Task Scheduler, so the log file is the only place
    # a failure shows up. One asset failing must not stop the other.
    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    failures = 0
    for name, collect in (("BTC", collect_btc), ("NVDA", collect_nvda)):
        try:
            inserted = collect()
            logging.info("%s: inserted %d bars", name, inserted)
            print(f"{name}: inserted {inserted} bars")
        except Exception:
            failures += 1
            logging.exception("%s: collection failed", name)
            print(f"{name}: FAILED - see {LOG_FILE}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
