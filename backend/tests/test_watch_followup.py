"""Follow-ups on watch items: only real headlines count as evidence."""
import datetime
import json

from app import watch_followup as w

T = datetime.datetime(2026, 12, 20, 12, 0)
HEADLINES = [
    {"Article_Title": "CPI comes in cooler than expected, easing rate fears"},
    {"Article_Title": "Bitcoin options worth $10 billion expire on Friday"},
]


def test_the_exact_headline_is_found():
    assert w.find_headline("CPI comes in cooler than expected, easing rate fears", HEADLINES) is HEADLINES[0]


def test_a_headline_copied_with_a_small_slip_is_still_found():
    assert w.find_headline("CPI comes in cooler than expected easing rate fears", HEADLINES) is HEADLINES[0]


def test_an_invented_headline_is_not_accepted():
    assert w.find_headline("Inflation report shows prices cooling sharply", HEADLINES) is None
    assert w.find_headline("", HEADLINES) is None


def _mood(hours_before, items):
    return {
        "Record_Time": T - datetime.timedelta(hours=hours_before),
        "Watch_Items_JSON": json.dumps([{"item": i} for i in items]),
    }


def test_first_raised_follows_the_unbroken_run_of_summaries():
    moods = [
        _mood(30, ["Government inflation data"]),     # an earlier, separate run
        _mood(20, ["Options contract expiry"]),        # gap: not in this one
        _mood(10, ["Government inflation data release"]),
        _mood(5, ["Government inflation data"]),
    ]
    assert w.first_raised("Government inflation data", moods, T) == T - datetime.timedelta(hours=10)


def test_an_item_never_raised_before_has_no_start():
    assert w.first_raised("Antitrust review", [_mood(5, ["Options contract expiry"])], T) is None
