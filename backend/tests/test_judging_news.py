"""How each headline is judged against what the price really did.

A move only counts if it is bigger than the asset's normal noise (1.96
standard deviations - the usual ~95% bar in event studies). Smaller moves,
and Neutral/Mixed calls, are honestly reported as Inconclusive."""

import datetime

import pytest

from app import impact
from conftest import as_ny, ny


# --- the noise bar -----------------------------------------------------------

def test_noise_bar_is_1_96_standard_deviations_per_asset_and_horizon():
    assert impact._move_threshold("BTC", 1) == round(1.96 * 0.195, 3)
    assert impact._move_threshold("NVDA", 24) == round(1.96 * 1.986, 3)


def test_unknown_asset_falls_back_to_the_default_bar():
    assert impact._move_threshold("ETH", 1) == impact.DEFAULT_MOVE_THRESHOLD


def test_nvidia_needs_a_bigger_move_than_bitcoin_in_the_first_hour():
    assert impact._move_threshold("NVDA", 1) > impact._move_threshold("BTC", 1)


# --- judging one move --------------------------------------------------------

@pytest.mark.parametrize(
    "sentiment, change, expected",
    [
        ("Bullish", 1.0, "Confirmed"),
        ("Bullish", -1.0, "Against Call"),
        ("Bearish", -1.0, "Confirmed"),
        ("Bearish", 1.0, "Against Call"),
        ("Bullish", 0.1, "Inconclusive"),  # inside normal noise
        ("Bearish", -0.49, "Inconclusive"),  # just under the bar
        ("Neutral", 5.0, "Inconclusive"),  # no direction was called
        ("Mixed", -5.0, "Inconclusive"),
        ("", 5.0, "Inconclusive"),
        (None, 5.0, "Inconclusive"),
        ("Bullish", None, "Too Early"),  # price not recorded yet
    ],
)
def test_judge_move(sentiment, change, expected):
    assert impact._judge_move(sentiment, change, threshold=0.5) == expected


def test_a_move_exactly_on_the_bar_counts():
    assert impact._judge_move("Bullish", 0.5, threshold=0.5) == "Confirmed"


def test_sentiment_is_case_and_space_insensitive():
    assert impact._judge_move("  BULLISH ", 1.0, threshold=0.5) == "Confirmed"


def test_next_day_reading_wins_over_first_hour_once_it_exists():
    # First hour looked like a win, but the next day went clearly the other way.
    assert impact._classify_outcome("BTC", "Bullish", change_1h=1.0, change_24h=-3.0) == "Against Call"


def test_first_hour_is_used_while_the_next_day_is_still_pending():
    assert impact._classify_outcome("BTC", "Bullish", change_1h=1.0, change_24h=None) == "Confirmed"


def test_same_size_move_can_be_real_for_bitcoin_but_noise_for_nvidia():
    assert impact._classify_outcome("BTC", "Bullish", 1.0, None) == "Confirmed"
    assert impact._classify_outcome("NVDA", "Bullish", 1.0, None) == "Inconclusive"


# --- when the before/after prices are taken --------------------------------

def test_bitcoin_trades_around_the_clock():
    event = datetime.datetime(2026, 12, 12, 3, 0)  # Saturday night
    start, oldest, may_follow, targets = impact._measurement_plan("BTC", event)
    assert start == event
    assert oldest == event - impact.MAX_PRICE_GAP
    assert may_follow is True
    assert targets[1] == event + datetime.timedelta(hours=1)
    assert targets[24] == event + datetime.timedelta(hours=24)


def test_nvidia_news_during_the_session_is_measured_immediately():
    event = ny(2026, 12, 10, 11, 0)
    start, _, may_follow, targets = impact._measurement_plan("NVDA", event)
    assert start == event
    assert may_follow is True
    assert as_ny(targets[24]) == datetime.datetime(2026, 12, 11, 11, 0)


def test_nvidia_weekend_news_waits_for_monday_open_and_uses_friday_close():
    event = ny(2026, 12, 12, 10, 0)  # Saturday
    start, oldest, may_follow, targets = impact._measurement_plan("NVDA", event)
    assert as_ny(start) == datetime.datetime(2026, 12, 14, 9, 30)
    assert as_ny(oldest) == datetime.datetime(2026, 12, 11, 16, 0)
    # A price after the open already contains the reaction - never use it as "before".
    assert may_follow is False
    assert as_ny(targets[1]) == datetime.datetime(2026, 12, 14, 10, 30)
    assert as_ny(targets[24]) == datetime.datetime(2026, 12, 15, 9, 30)


# --- small helpers -----------------------------------------------------------

@pytest.mark.parametrize(
    "base, new, expected",
    [(100, 102, 2.0), (100, 97.5, -2.5), (130.63, 126.31, -3.31), (0, 5, None), (None, 5, None), (5, None, None)],
)
def test_percent_change(base, new, expected):
    assert impact._pct_change(base, new) == expected


def test_alternative_sentiment_words_are_unified():
    assert impact.normalize_sentiment("Positive") == "Bullish"
    assert impact.normalize_sentiment("Negative") == "Bearish"
    assert impact.normalize_sentiment(" Bearish ") == "Bearish"
    assert impact.normalize_sentiment("") is None
    assert impact.normalize_sentiment(None) is None


def test_broken_text_values_are_discarded():
    assert impact._clean_str("undefined") == ""
    assert impact._clean_str("  ") == ""
    assert impact._clean_str(" Nvidia beats ") == "Nvidia beats"


def test_headline_falls_back_to_a_shortened_summary():
    assert impact._derive_headline("Real title", "summary") == "Real title"
    assert impact._derive_headline("undefined", "Short summary") == "Short summary"
    assert impact._derive_headline(None, None) == "Market signal"
    long = impact._derive_headline(None, "x" * 300)
    assert len(long) == 141 and long.endswith("…")


@pytest.mark.parametrize(
    "text, expected",
    [
        ("US expands chip export ban to China", "Regulation / Political"),
        ("Fed signals rate cut in March", "Macro / Fed"),
        ("Nvidia beats earnings estimates", "Earnings / Guidance"),
        ("Spot Bitcoin ETF sees record inflow", "Institutional / ETF"),
        ("Missile strike escalates conflict", "Geopolitics / War"),
        ("Bitcoin price drifts sideways", "Market Structure"),
    ],
)
def test_news_category(text, expected):
    assert impact.classify_category(text) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [("0.85", 0.85), ("0.90", 0.9), ("1", 1.0), (0.6, 0.6),
     ("0", None), ("0.00", None), ("4", None), ("High", None), ("", None), (None, None)],
)
def test_only_real_probabilities_count_as_confidence(raw, expected):
    # Early rows held 0, whole numbers or words - "not given", never 0% or 400%.
    assert impact._to_confidence(raw) == expected
