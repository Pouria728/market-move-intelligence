"""Whose move was it this week: market, group and own layers."""

import datetime

from app import week_breakdown as w

DT = datetime.datetime


def test_layers_add_up_to_the_assets_move():
    layers = w.split(own=-8.55, group=-3.42, market=-4.05)
    assert layers == {"market": -4.05, "group": 0.63, "own": -5.13}
    assert round(sum(layers.values()), 2) == -8.55


def test_no_layers_without_both_benchmarks():
    assert w.split(own=-8.0, group=None, market=-4.0) is None
    assert w.split(own=-8.0, group=-3.0, market=None) is None


def test_main_driver_needs_at_least_half_of_all_movement():
    assert w.main_driver({"market": -4.05, "group": 0.63, "own": -5.14}) == "own"
    assert w.main_driver({"market": -4.05, "group": -3.31, "own": -0.27}) == "market"
    assert w.main_driver({"market": 1.0, "group": 1.0, "own": 1.0}) == "mixed"
    assert w.main_driver({"market": 0.0, "group": 0.0, "own": 0.0}) == "mixed"


def test_stock_market_closed_at_the_weekend_uses_fridays_close():
    friday_close = DT(2026, 12, 11, 22, 0)
    times = [DT(2026, 12, 4, 22, 0), friday_close]
    values = [100.0, 96.0]
    sunday = DT(2026, 12, 13, 18, 0)
    assert w.change(times, values, DT(2026, 12, 6, 18, 0), sunday) == -4.0


def test_too_old_prices_are_not_used():
    times = [DT(2026, 11, 1, 22, 0)]
    assert w.price_at(times, [100.0], DT(2026, 12, 11, 18, 0)) is None
