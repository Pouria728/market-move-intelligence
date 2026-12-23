"""Borrowed bets on Bitcoin, each reading against its own usual level."""
from app import leverage

HOUR = 3_600_000


def _oi(values):
    return [{"timestamp": i * HOUR, "sumOpenInterest": v} for i, v in enumerate(values)]


def _funding(rates):
    return [{"fundingTime": i * 8 * HOUR, "fundingRate": r / 100} for i, r in enumerate(rates)]


def test_the_standard_fee_is_not_called_crowded():
    # 0.01% is the most common value; it must not read as "a lot".
    out = leverage.summarize([], _funding([0.01] * 200 + [0.005] * 50 + [0.01]), [])
    assert out["funding"]["level"] == "usual"


def test_a_fee_above_the_standard_and_past_readings_is_crowded():
    out = leverage.summarize([], _funding([0.01] * 200 + [0.03]), [])
    assert out["funding"]["level"] == "risers_paying_a_lot"


def test_a_negative_fee_means_fallers_are_paying():
    out = leverage.summarize([], _funding([0.01] * 100 + [-0.004]), [])
    assert out["funding"]["level"] == "fallers_paying"


def test_a_rush_of_closed_bets_is_flagged():
    # A month of small wiggles, then open positions drop 12% in a day.
    calm = [100_000 * (1 + 0.002 * ((i % 5) - 2)) for i in range(500)]
    crash = calm + [calm[-1] * (1 - 0.12 * k / 24) for k in range(1, 25)]
    out = leverage.summarize(_oi(crash), [], [])
    assert out["openInterest"]["bigDrop"] is True
    assert out["openInterest"]["level"] == "much_more"


def test_an_ordinary_day_is_not_flagged():
    calm = [100_000 * (1 + 0.01 * ((i % 48) / 48)) for i in range(520)]
    out = leverage.summarize(_oi(calm), [], [])
    assert out["openInterest"]["bigDrop"] is False
