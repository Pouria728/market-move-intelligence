"""The bar a move must pass follows calm and stormy spells: it is the size
ordinary readings stayed within 19 times in 20 over the 60 days before."""
import datetime

import pytest

from app import impact, noise

START = datetime.datetime(2026, 9, 1)


def _model(readings, horizon=24, raw=None):
    """Readings one hour apart; `readings` are the peer-adjusted moves."""
    ends = [START + datetime.timedelta(hours=i) for i in range(len(readings))]
    values = {1: [], 24: [], "raw1": [], "raw24": []}
    stamps = {1: [], 24: [], "raw1": [], "raw24": []}
    values[horizon], stamps[horizon] = list(readings), ends
    if raw is not None:
        values[f"raw{horizon}"], stamps[f"raw{horizon}"] = list(raw), ends
    return noise.NoiseModel(stamps, values)


def test_the_bar_is_what_ordinary_readings_stayed_within_19_times_in_20():
    readings = [0.1 * (i % 20 + 1) for i in range(200)]  # sizes 0.1 .. 2.0, evenly
    model = _model(readings)
    bar = model.bar(24, START + datetime.timedelta(hours=300))
    passed = sum(1 for r in readings if abs(r) > bar)
    assert passed / len(readings) <= 0.05
    assert bar == pytest.approx(1.9)


def test_too_few_readings_gives_no_bar():
    model = _model([1.0] * (noise.MIN_SAMPLES[24] - 1))
    assert model.bar(24, START + datetime.timedelta(days=30)) is None


def test_readings_after_the_headline_are_never_used():
    # Calm before, a storm after: a headline in the calm keeps the calm bar.
    calm, storm = [0.5] * 200, [9.0] * 200
    model = _model(calm + storm)
    headline = START + datetime.timedelta(hours=200)
    assert model.bar(24, headline) == 0.5


def test_old_readings_fall_out_of_the_60_day_window():
    hours_60_days = noise.WINDOW_DAYS * 24
    model = _model([9.0] * 200 + [0.5] * hours_60_days)
    late = START + datetime.timedelta(hours=200 + hours_60_days)
    assert model.bar(24, late) == 0.5


def test_a_stormy_spell_raises_the_bar():
    model = _model([0.5] * 300 + [3.0] * 300)
    calm_bar = model.bar(24, START + datetime.timedelta(hours=300))
    stormy_bar = model.bar(24, START + datetime.timedelta(hours=600))
    assert stormy_bar > calm_bar


def test_mood_forecasts_use_the_plain_price_bar():
    model = _model([0.5] * 300, raw=[2.0] * 300)
    at = START + datetime.timedelta(hours=300)
    assert model.bar(24, at) == 0.5
    assert model.bar(24, at, raw=True) == 2.0


def test_without_a_time_the_fixed_bar_is_used():
    assert impact._move_threshold("BTC", 24) == impact._fixed_threshold("BTC", 24)


def test_a_move_is_judged_against_the_bar_its_headline_carries():
    # Same median move, judged once in a calm spell and once in a stormy one.
    def move(threshold):
        return [
            {
                "Sentiment": "Bullish",
                "Confidence": 0.8,
                "Change_1h_Percent": 0.2,
                "Change_24h_Percent": 2.5,
                "Threshold_24h_Percent": threshold,
            }
        ]

    assert impact._judge_market_move("BTC", move(1.5))["Outcome"] == "Confirmed"
    assert impact._judge_market_move("BTC", move(3.5))["Outcome"] == "Inconclusive"
