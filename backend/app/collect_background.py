"""Background collection for the dashboard, run every 10 minutes by the
Windows scheduled task NVDA_BTC_VolumeCollector:

  - new 5-minute traded-volume bars (collect_volume.py),
  - 5-minute QQQ prices incl. pre-market / after-hours, the whole-market
    yardstick for Nvidia's neighbour news (collect_market_extended.py), and
  - a Stocktwits reading per asset at most every 30 minutes
    (crowd_mood.store_snapshot_if_due), so its "usual level" keeps learning
    while the dashboard is closed, and
  - the calendar of scheduled events (Fed decisions, inflation / jobs /
    spending reports, Nvidia earnings), refreshed every 12 hours
    (collect_events.py), and
  - a count of the price-forecast sentences the AI still writes, although its
    instructions forbid them (forecast_check.py).

Run from the backend folder:  python -m app.collect_background
Everything is logged to collect_volume.log; one part failing doesn't stop
the others.
"""

import logging
import sys

from . import collect_events, collect_market_extended, collect_volume, crowd_mood, forecast_check


def main() -> int:
    failures = collect_volume.main()  # also sets up logging to collect_volume.log
    try:
        added = collect_market_extended.collect_qqq()
        logging.info("QQQ: inserted %d extended-hours bars", added)
        print(f"QQQ: inserted {added} extended-hours bars")
    except Exception:
        failures = 1
        logging.exception("QQQ: extended-hours collection failed")
        print(f"QQQ: FAILED - see {collect_volume.LOG_FILE}")
    for symbol in crowd_mood.STOCKTWITS_SYMBOLS:
        try:
            stored = crowd_mood.store_snapshot_if_due(symbol)
            logging.info("%s: Stocktwits reading %s", symbol, "stored" if stored else "not due yet")
            print(f"{symbol}: Stocktwits reading {'stored' if stored else 'not due yet'}")
        except Exception:
            failures = 1
            logging.exception("%s: Stocktwits reading failed", symbol)
            print(f"{symbol}: Stocktwits reading FAILED - see {collect_volume.LOG_FILE}")
    try:
        saved = collect_events.collect_if_due()
        logging.info("Events: %s", "not due yet" if saved is None else f"{saved} dates refreshed")
        print(f"Events: {'not due yet' if saved is None else f'{saved} dates refreshed'}")
    except Exception:
        failures = 1
        logging.exception("Events: calendar refresh failed")
        print(f"Events: FAILED - see {collect_volume.LOG_FILE}")
    try:
        forecast_check.record()
        logging.info("Forecast sentences: counted")
        print("Forecast sentences: counted")
    except Exception:
        failures = 1
        logging.exception("Forecast sentences: counting failed")
        print(f"Forecast sentences: FAILED - see {collect_volume.LOG_FILE}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
