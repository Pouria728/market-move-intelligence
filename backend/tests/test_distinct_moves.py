"""The biggest-movers list: one big day must not be listed several times,
and moves that could not be adjusted for the benchmark are not ranked."""
import datetime

from app import impact
from app.extended_hours import ExtendedSeries, measure


def _entry(signal_id, start, change_24h, *, importance="Medium", bench_24h=1.0, days=1):
    begin = datetime.datetime(2026, 12, 16) + datetime.timedelta(hours=start)
    return {
        "Signal_ID": signal_id,
        "Event_Time": begin.isoformat(),
        "Measured_From": begin.isoformat(),
        "Measured_Until": (begin + datetime.timedelta(days=days)).isoformat(),
        "Importance": importance,
        "Change_1h_Percent": 0.1,
        "Change_24h_Percent": change_24h,
        "Raw_Change_1h_Percent": 0.2,
        "Raw_Change_24h_Percent": change_24h,
        "Benchmark_Change_1h_Percent": 0.1,
        "Benchmark_Change_24h_Percent": bench_24h,
    }


def test_one_crash_caught_by_several_headlines_is_listed_once():
    # Three headlines a few hours apart, all "catching" the same next-day fall.
    entries = [_entry(1, 0, -5.8), _entry(2, 6, -5.2), _entry(3, 9, -4.9), _entry(4, 40, 3.0)]
    picked = impact.pick_distinct_moves(entries, top_n=5)
    assert [e["Signal_ID"] for e in picked] == [1, 4]
    assert picked[0]["Same_Move_Headlines"] == 2
    assert picked[1]["Same_Move_Headlines"] == 0


def test_back_to_back_windows_are_different_moves():
    # Window 1 ends exactly where window 2 starts: no shared prices.
    picked = impact.pick_distinct_moves([_entry(1, 0, 4.0), _entry(2, 24, 3.0)], top_n=5)
    assert [e["Signal_ID"] for e in picked] == [1, 2]


def test_a_batch_measured_from_one_moment_is_shown_by_its_most_important_headline():
    entries = [_entry(1, 0, 6.0), _entry(2, 0, 6.0, importance="High"), _entry(3, 0, 6.0)]
    picked = impact.pick_distinct_moves(entries, top_n=5)
    assert [e["Signal_ID"] for e in picked] == [2]
    assert picked[0]["Same_Move_Headlines"] == 2


def test_a_move_without_a_benchmark_reading_is_not_ranked():
    # A raw +9% would top the list just by riding a market-wide swing.
    entries = [_entry(1, 0, 9.0, bench_24h=None), _entry(2, 30, 2.0)]
    picked = impact.pick_distinct_moves(entries, top_n=5)
    assert [e["Signal_ID"] for e in picked] == [2]


def test_the_list_keeps_only_top_n_but_still_counts_shared_headlines():
    entries = [_entry(i, i * 30, 10.0 - i) for i in range(4)] + [_entry(9, 2, 1.0)]
    picked = impact.pick_distinct_moves(entries, top_n=2)
    assert [e["Signal_ID"] for e in picked] == [0, 1]
    assert picked[0]["Same_Move_Headlines"] == 1


def test_cached_entries_are_not_changed():
    entries = [_entry(1, 0, -5.8), _entry(2, 6, -5.2)]
    impact.pick_distinct_moves(entries, top_n=5)
    assert "Same_Move_Headlines" not in entries[0]


def _series(bars):
    series = ExtendedSeries.__new__(ExtendedSeries)
    series.times = [t for t, _ in bars]
    series.prices = [p for _, p in bars]
    return series


def test_thin_benchmark_with_no_bar_at_the_pre_market_open_still_gets_a_day_reading():
    # SMH prints nothing until 4:25 on the target morning; Nvidia prints at 4:05.
    day = datetime.datetime(2026, 12, 18, 10, 0)
    target = datetime.datetime(2026, 12, 21, 10, 0)
    plan = {
        "start": day,
        "baseline_cutoff": day,
        "baseline_max_age": datetime.timedelta(days=5),
        "targets": {1: day + datetime.timedelta(hours=1), 24: target},
    }
    bars = [
        (day - datetime.timedelta(hours=8), 100.0),
        (day + datetime.timedelta(minutes=5), 101.0),
        (day + datetime.timedelta(hours=1), 102.0),
        (target - datetime.timedelta(hours=14), 104.0),  # Friday evening close
        (target + datetime.timedelta(minutes=25), 108.0),
    ]
    now = target + datetime.timedelta(days=1)
    assert measure(_series(bars), plan, now)[24] == 108.0

    # ...but not when the first bar is much later than that.
    late = bars[:-1] + [(target + datetime.timedelta(hours=2), 108.0)]
    assert measure(_series(late), plan, now)[24] is None
