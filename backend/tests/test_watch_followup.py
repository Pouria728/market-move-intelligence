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


def _summary(hour, followups):
    return {
        "Record_Time": datetime.datetime(2026, 12, 24, hour),
        "Watch_Followups_JSON": json.dumps(followups),
    }


EXPORT_HEADLINE = {
    "Article_Title": "Congress sends China chip curbs to the White House",
    "Published_Time": datetime.datetime(2026, 12, 23, 18),
}


def test_a_later_no_news_yet_does_not_erase_an_earlier_real_verdict():
    item = "White House decision on chip export curbs"
    moods = [
        _summary(2, [{"item": item, "outcome": "bad_sign", "evidence": EXPORT_HEADLINE["Article_Title"]}]),
        _summary(12, [{"item": item, "outcome": "no_news_yet", "evidence": ""}]),
    ]
    verdicts, waiting, dropped = w.pick_verdicts(moods, [EXPORT_HEADLINE])
    assert [v[1]["outcome"] for v in verdicts] == ["bad_sign"]
    assert waiting == 0 and dropped == 0


def test_the_newest_real_verdict_wins_over_an_older_one():
    item = "White House decision on chip export curbs"
    moods = [
        _summary(2, [{"item": item, "outcome": "bad_sign", "evidence": EXPORT_HEADLINE["Article_Title"]}]),
        _summary(4, [{"item": item, "outcome": "mixed", "evidence": EXPORT_HEADLINE["Article_Title"]}]),
    ]
    verdicts, _, _ = w.pick_verdicts(moods, [EXPORT_HEADLINE])
    assert [v[1]["outcome"] for v in verdicts] == ["mixed"]


def test_an_item_never_resolved_counts_once_as_waiting():
    moods = [
        _summary(2, [{"item": "US inflation report", "outcome": "no_news_yet", "evidence": ""}]),
        _summary(4, [{"item": "US inflation report", "outcome": "no_news_yet", "evidence": ""}]),
    ]
    verdicts, waiting, _ = w.pick_verdicts(moods, [])
    assert verdicts == [] and waiting == 1


def test_a_verdict_naming_a_headline_we_do_not_have_is_dropped():
    moods = [_summary(2, [{"item": "Chip export curbs", "outcome": "bad_sign", "evidence": "A headline nobody published"}])]
    verdicts, waiting, dropped = w.pick_verdicts(moods, [EXPORT_HEADLINE])
    assert verdicts == [] and dropped == 1 and waiting == 0


def test_a_short_and_a_long_wording_of_one_item_count_once():
    short = "Details regarding reported SpaceX collaboration"
    long = ("Details regarding the reported SpaceX collaboration (good sign: A confirmed "
            "hardware supply agreement; bad sign: Reports dismissed as early informal talks)")
    headline = {"Article_Title": "SpaceX-Nvidia deal signals AI power consolidation",
                "Published_Time": datetime.datetime(2026, 12, 23, 17)}
    moods = [
        _summary(1, [{"item": long, "outcome": "good_sign", "evidence": headline["Article_Title"]}]),
        _summary(3, [{"item": short, "outcome": "good_sign", "evidence": headline["Article_Title"]}]),
    ]
    verdicts, _, _ = w.pick_verdicts(moods, [headline])
    assert len(verdicts) == 1


def test_a_headline_from_before_we_started_watching_is_not_an_outcome():
    item = "White House decision on chip export curbs"
    watched = {"item": item, "good_sign": "", "bad_sign": ""}
    raised = {"Record_Time": datetime.datetime(2026, 12, 24, 1),
              "Watch_Items_JSON": json.dumps([watched]), "Watch_Followups_JSON": "[]"}
    report = _summary(3, [{"item": item, "outcome": "bad_sign", "evidence": EXPORT_HEADLINE["Article_Title"]}])
    report["Watch_Items_JSON"] = json.dumps([watched])
    verdicts, _, dropped = w.pick_verdicts([raised, report], [EXPORT_HEADLINE])
    assert verdicts == [] and dropped == 1
