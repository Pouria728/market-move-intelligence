"""Shared helpers for the backend tests.

None of these tests touch SQL Server: every database call is replaced with
small, hand-made data whose correct answer is known in advance.
"""

import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app import market_hours  # noqa: E402


def ny(year, month, day, hour=12, minute=0):
    """A New York wall-clock time, turned into the naive local time the app
    uses everywhere. Keeps the tests correct on any machine's time zone
    (a laptop in Madrid or a CI runner in UTC)."""
    aware = datetime.datetime(year, month, day, hour, minute, tzinfo=market_hours.NEW_YORK)
    return market_hours._to_local(aware)


def as_ny(local_dt):
    """The New York wall-clock time of a local datetime, for readable asserts."""
    return market_hours._to_new_york(local_dt).replace(tzinfo=None)
