"""Grading the AI honestly.

Several headlines often land on the same price move; counting each one
would let one busy day outweigh every other day. So headlines are grouped
into market moves, and each move is judged once. Rival news inside a
measurement window, and closed-market batches pointing both ways, are
handled with the standard event-study "clean window" rules."""

import datetime

from app import impact


T0 = datetime.datetime(2026, 12, 1, 10, 0)


def entry(minutes=0, sentiment="Bullish", outcome="Confirmed", confidence=0.8,
          change_1h=None, change_24h=None, importance="Medium", published_minutes=None):
    start = T0 + datetime.timedelta(minutes=minutes)
    published = start if published_minutes is None else T0 + datetime.timedelta(minutes=published_minutes)
    return {
        "Measured_From": start.isoformat(),
        "Event_Time": published.isoformat(),
        "Sentiment": sentiment,
        "Outcome": outcome,
        "Confidence": confidence,
        "Change_1h_Percent": change_1h,
        "Change_24h_Percent": change_24h,
        "Importance": importance,
        "_Day_Target": start + datetime.timedelta(hours=24),
    }


# --- grouping headlines into market moves ----------------------------------

def test_headlines_within_an_hour_are_one_market_move():
    moves = impact._group_into_market_moves([entry(0), entry(20), entry(55), entry(180)])
    assert [len(m) for m in moves] == [3, 1]


def test_pending_headlines_are_not_graded_yet():
    moves = impact._group_into_market_moves([entry(0, outcome="Too Early"), entry(5, outcome="No Price Data")])
    assert moves == []


def test_grouping_does_not_depend_on_input_order():
    shuffled = [entry(180), entry(0), entry(20)]
    assert [len(m) for m in impact._group_into_market_moves(shuffled)] == [2, 1]


# --- judging one market move -----------------------------------------------

def test_move_follows_the_majority_call_and_the_median_change():
    move = [
        entry(0, "Bullish", change_24h=3.0, confidence=0.9),
        entry(5, "Bullish", change_24h=2.5, confidence=0.7),
        entry(9, "Bearish", change_24h=2.8),
    ]
    result = impact._judge_market_move("BTC", move)
    assert result["Outcome"] == "Confirmed"
    assert round(result["Confidence"], 2) == 0.80  # average of the winning side only


def test_a_tie_between_bullish_and_bearish_is_inconclusive():
    move = [entry(0, "Bullish", change_24h=5.0), entry(5, "Bearish", change_24h=5.0)]
    assert impact._judge_market_move("BTC", move)["Outcome"] == "Inconclusive"


def test_move_without_any_price_reading_is_inconclusive():
    assert impact._judge_market_move("BTC", [entry(0)])["Outcome"] == "Inconclusive"


def test_later_rival_news_inside_the_day_switches_to_the_first_hour():
    e = entry(0, "Bullish", change_1h=1.0, change_24h=-5.0)
    e["Later_News_In_Day"] = True
    e["Later_News_In_Hour"] = False
    # The day-long drop belongs to the later news; the clean first hour agreed with the call.
    assert impact._judge_market_move("BTC", [e])["Outcome"] == "Confirmed"


def test_mixed_closed_market_batch_is_never_scored():
    e = entry(0, "Bullish", change_24h=9.0)
    e["Closed_Market_Mixed"] = True
    assert impact._judge_market_move("NVDA", [e])["Outcome"] == "Inconclusive"


# --- clean-window rule -----------------------------------------------------

def test_rival_news_in_the_first_hour_makes_the_reading_inconclusive():
    ours = entry(0, "Bullish", outcome="Confirmed", change_1h=0.5)
    rival = entry(30, "Bearish", importance="High", outcome="Confirmed", change_1h=-2.0)
    impact._mark_later_news_overlap("BTC", [ours, rival])
    assert ours["Later_News_In_Hour"] is True
    assert ours["Outcome"] == "Inconclusive"


def test_rival_news_later_in_the_day_judges_on_the_first_hour():
    ours = entry(0, "Bullish", outcome="Against Call", change_1h=0.5, change_24h=-4.0)
    rival = entry(300, "Bearish", importance="High", outcome="Confirmed", change_1h=-2.0)
    impact._mark_later_news_overlap("BTC", [ours, rival])
    assert ours["Later_News_In_Day"] is True and ours["Later_News_In_Hour"] is False
    assert ours["Outcome"] == "Confirmed"  # first hour +0.5% clears BTC's 1h bar


def test_same_direction_follow_up_is_not_a_rival():
    ours = entry(0, "Bullish", outcome="Confirmed", change_1h=0.5)
    echo = entry(20, "Bullish", importance="High", outcome="Confirmed", change_1h=2.0)
    impact._mark_later_news_overlap("BTC", [ours, echo])
    assert "Later_News_In_Day" not in ours
    assert ours["Outcome"] == "Confirmed"


def test_low_importance_or_small_rival_moves_are_ignored():
    ours = entry(0, "Bullish", outcome="Confirmed", change_1h=0.5)
    quiet = entry(20, "Bearish", importance="Medium", change_1h=-3.0)
    tiny = entry(25, "Bearish", importance="High", change_1h=-0.1)
    impact._mark_later_news_overlap("BTC", [ours, quiet, tiny])
    assert ours["Outcome"] == "Confirmed"


def test_closed_market_batch_with_important_news_both_ways_is_inconclusive():
    # Weekend headlines all measured from the same Monday open.
    good = entry(0, "Bullish", importance="High", outcome="Confirmed", published_minutes=-2000)
    bad = entry(0, "Bearish", importance="High", outcome="Against Call", published_minutes=-1000)
    impact._mark_mixed_closed_market_news("NVDA", [good, bad])
    assert good["Outcome"] == bad["Outcome"] == "Inconclusive"
    assert good["Closed_Market_Mixed"] is True


def test_closed_market_rule_does_not_apply_to_bitcoin():
    good = entry(0, "Bullish", importance="High", outcome="Confirmed", published_minutes=-2000)
    bad = entry(0, "Bearish", importance="High", outcome="Against Call", published_minutes=-1000)
    impact._mark_mixed_closed_market_news("BTC", [good, bad])
    assert good["Outcome"] == "Confirmed"


def test_closed_market_batch_pointing_one_way_is_still_scored():
    a = entry(0, "Bullish", importance="High", outcome="Confirmed", published_minutes=-2000)
    b = entry(0, "Bullish", importance="High", outcome="Confirmed", published_minutes=-1000)
    impact._mark_mixed_closed_market_news("NVDA", [a, b])
    assert a["Outcome"] == "Confirmed"


# --- confidence check (calibration) ---------------------------------------

def test_confidence_buckets_report_real_accuracy():
    moves = [
        {"Confidence": 0.9, "Outcome": "Confirmed"},
        {"Confidence": 0.85, "Outcome": "Against Call"},
        {"Confidence": 0.95, "Outcome": "Inconclusive"},  # counted, but not decisive
        {"Confidence": 0.5, "Outcome": "Confirmed"},
        {"Confidence": None, "Outcome": "Confirmed"},  # no stated confidence -> no bucket
    ]
    low, medium, high = impact._confidence_breakdown(moves)
    assert (low["Signal_Count"], low["Accuracy_Percent"]) == (1, 100.0)
    assert medium["Signal_Count"] == 0 and medium["Accuracy_Percent"] is None
    assert high["Signal_Count"] == 3
    assert high["Decisive_Count"] == 2
    assert high["Accuracy_Percent"] == 50.0
    assert high["Avg_Confidence_Percent"] == 87.5


def test_calibration_error_is_the_weighted_gap_between_confidence_and_accuracy():
    breakdown = [
        {"Decisive_Count": 3, "Avg_Confidence_Percent": 90.0, "Accuracy_Percent": 60.0},  # 30-pt gap
        {"Decisive_Count": 1, "Avg_Confidence_Percent": 70.0, "Accuracy_Percent": 70.0},  # perfect
        {"Decisive_Count": 0, "Avg_Confidence_Percent": None, "Accuracy_Percent": None},  # ignored
    ]
    assert impact._expected_calibration_error(breakdown) == 22.5


def test_calibration_error_is_none_without_decisive_calls():
    assert impact._expected_calibration_error([]) is None


# --- the whole track record, end to end ------------------------------------

def test_track_record_counts_each_market_move_once(monkeypatch):
    entries = [
        # One busy move: three bullish headlines, price clearly up -> one Confirmed.
        entry(0, "Bullish", change_24h=3.0, confidence=0.9),
        entry(10, "Bullish", change_24h=3.0, confidence=0.9),
        entry(20, "Bullish", change_24h=3.0, confidence=0.9),
        # A separate move the next day, bearish call but price up -> Against Call.
        entry(1440, "Bearish", outcome="Against Call", change_24h=2.5, confidence=0.7),
        # Price inside normal noise -> Inconclusive.
        entry(2880, "Bullish", outcome="Inconclusive", change_24h=0.2, confidence=0.6),
        # Still waiting for its price.
        entry(4320, "Bullish", outcome="Too Early"),
    ]
    for e in entries:
        e.pop("_Day_Target")
    monkeypatch.setattr(impact, "build_news_impact", lambda symbol, limit: entries)

    record = impact.compute_track_record("BTC")

    assert record["Total_Signals"] == 6
    assert record["Market_Moves"] == 3
    assert record["Confirmed"] == 1
    assert record["Against_Call"] == 1
    assert record["Inconclusive"] == 1
    assert record["Too_Early"] == 1
    assert record["Directional_Accuracy_Percent"] == 50.0
    # Per-headline view would have looked better (3 of 4) - the reason moves are counted once.
    assert record["Signal_Directional_Accuracy_Percent"] == 75.0
