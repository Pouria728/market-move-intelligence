"""AI summary freshness and the Nvidia -> Bitcoin spillover yardstick."""

import datetime

from app import impact, main, spillover


# --- how far price moved since the AI summary was written ------------------

def test_change_since_summary(monkeypatch):
    monkeypatch.setattr(main.db, "fetch_one", lambda sql, params: {"Price": 130.63})
    row = {"Asset_Symbol": "NVDA", "Mood_Record_Time": "2026-12-08T19:32:10", "Current_Price": 126.31}
    assert main._mood_drift(row) == {"Price_At_Mood": 130.63, "Change_Since_Mood_Percent": -3.31}


def test_no_drift_without_a_price_near_the_summary(monkeypatch):
    monkeypatch.setattr(main.db, "fetch_one", lambda sql, params: None)
    row = {"Asset_Symbol": "BTC", "Mood_Record_Time": "2026-12-08T19:32:10", "Current_Price": 50000}
    assert main._mood_drift(row)["Change_Since_Mood_Percent"] is None


def test_no_drift_when_the_summary_time_is_missing_or_broken():
    assert main._mood_drift({"Current_Price": 1})["Price_At_Mood"] is None
    assert main._mood_drift({"Mood_Record_Time": "not a date", "Current_Price": 1})["Price_At_Mood"] is None


# --- AI mood track record never counts broken or excluded rows -------------

def test_mood_track_record_skips_failed_and_excluded_rows(monkeypatch):
    seen = []

    def fake_fetch_all_raw(sql, params):
        seen.append(sql)
        return []

    monkeypatch.setattr(impact.db, "fetch_all_raw", fake_fetch_all_raw)
    impact.build_mood_impact("BTC", limit=10)
    query = " ".join(seen[0].split())
    assert "Is_Excluded = 0" in query
    assert "Market_Mood <> 'Parsing Failed'" in query


# --- spillover significance bar --------------------------------------------

def test_spillover_bar_needs_enough_history():
    assert spillover._robust_bar([0.1] * 10) is None


def test_spillover_bar_ignores_one_extreme_outlier():
    calm = [-0.2, -0.1, 0.0, 0.1, 0.2] * 4
    with_crash = calm[:-1] + [-25.0]
    # A single crash day barely changes the bar - the median-based noise
    # measure is robust, unlike a plain standard deviation.
    assert abs(spillover._robust_bar(with_crash) - spillover._robust_bar(calm)) < 0.05


def test_spillover_bar_is_1_96_robust_standard_deviations():
    values = [-1.0, 1.0] * 6
    # median 0, every absolute deviation 1 -> 1.96 * 1.4826 * 1
    assert round(spillover._robust_bar(values), 4) == round(1.96 * 1.4826, 4)
