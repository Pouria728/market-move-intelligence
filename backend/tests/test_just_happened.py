"""Just happened: the headline that reports an event's result, when the
reaction starts, and how the first hour compares with a normal hour."""

import datetime

from app import just_happened as jh

DT = datetime.datetime


def headline(title, minutes_after, importance="High", base=DT(2026, 12, 9, 20, 0)):
    return {
        "Article_Title": title,
        "Published_Time": base + datetime.timedelta(minutes=minutes_after),
        "Importance": importance,
        "Source_Name": "Feed",
        "Source_URL": "https://example.com/" + str(minutes_after),
    }


FED = DT(2026, 12, 9, 20, 0)


def test_outcome_is_first_matching_headline_after_the_event():
    found = jh.pick_outcome("fed", FED, [
        headline("Bitcoin slips before the Fed", -30),
        headline("Fed raises rates despite calls for cuts", 80),
        headline("Powell says more hikes possible", 150),
    ])
    assert found["title"] == "Fed raises rates despite calls for cuts"


def test_outcome_prefers_high_importance():
    found = jh.pick_outcome("fed", FED, [
        headline("Fed holds rates, markets shrug", 10, importance="Medium"),
        headline("Fed raises rates in surprise move", 40, importance="High"),
    ])
    assert found["title"] == "Fed raises rates in surprise move"


def test_outcome_ignores_unrelated_low_and_late_headlines():
    assert jh.pick_outcome("fed", FED, [
        headline("Nvidia unveils new chip", 20),
        headline("Fed raises rates", 30, importance="Low"),
        headline("Fed raises rates", 13 * 60),
    ]) is None


def test_outcome_words_depend_on_the_kind_of_event():
    cpi = DT(2026, 12, 10, 14, 30)
    items = [headline("Inflation cools more than expected", 30, base=cpi)]
    assert jh.pick_outcome("cpi", cpi, items)["title"].startswith("Inflation")
    assert jh.pick_outcome("jobs", cpi, items) is None


def test_compare_label_bands():
    assert jh.compare_label(-1.94, 0.19) == "much_bigger"
    assert jh.compare_label(1.0, 0.6) == "bigger"
    assert jh.compare_label(-0.32, 0.33) == "normal"
    assert jh.compare_label(0.1, 0.5) == "smaller"
    assert jh.compare_label(None, 0.5) is None
    assert jh.compare_label(0.4, None) is None


def test_bitcoin_reacts_at_the_event_time_even_on_a_saturday():
    saturday = DT(2026, 12, 12, 15, 0)
    prices = jh.PriceSeries([saturday + datetime.timedelta(minutes=5)], [100.0])
    assert jh.reaction_start("BTC", saturday, prices) == saturday


def test_nvidia_on_a_weekend_reacts_at_the_first_trade_after():
    saturday = DT(2026, 12, 12, 15, 0)
    monday_pre = DT(2026, 12, 14, 10, 5)   # 4:05 New York
    prices = jh.PriceSeries([DT(2026, 12, 11, 22, 0), monday_pre], [100.0, 101.0])
    assert jh.reaction_start("NVDA", saturday, prices) == monday_pre


def test_nvidia_premarket_report_reacts_at_once():
    cpi = DT(2026, 12, 10, 14, 30)          # 8:30 New York, pre-market
    prices = jh.PriceSeries([cpi], [100.0])
    assert jh.reaction_start("NVDA", cpi, prices) == cpi


def _hourly(start, days, step_percent):
    """Hourly prices where every hour moves `step_percent`."""
    times, prices, p = [], [], 100.0
    t = start
    while t < start + datetime.timedelta(days=days):
        times.append(t)
        prices.append(p)
        p *= 1 + step_percent / 100
        t += datetime.timedelta(minutes=30)
    return jh.PriceSeries(times, prices)


def test_normal_hour_is_the_median_of_quiet_days():
    start = DT(2026, 12, 9, 20, 0)
    prices = _hourly(start - datetime.timedelta(days=62), 63, 0.1)   # two half-hours = ~0.2%
    usual = jh.normal_hour("BTC", start, prices, busy_days=set())
    assert abs(usual - 0.2001) < 0.001


def test_normal_hour_skips_event_days_and_needs_enough_days():
    start = DT(2026, 12, 9, 20, 0)
    prices = _hourly(start - datetime.timedelta(days=10), 11, 0.1)
    assert jh.normal_hour("BTC", start, prices, busy_days=set()) is None   # only 10 days
    prices = _hourly(start - datetime.timedelta(days=62), 63, 0.1)
    busy = {(start - datetime.timedelta(days=d)).date() for d in range(1, 50)}
    assert jh.normal_hour("BTC", start, prices, busy_days=busy) is None    # 11 quiet days left
