"""NVIDIA only trades 9:30-16:00 New York time on weekdays that are not
exchange holidays. News that lands outside those hours can only move the
price at the next open - so these rules decide *when* a reaction is measured."""

import datetime

from app import market_hours
from conftest import as_ny, ny


def test_weekdays_trade_weekends_do_not():
    assert market_hours.is_trading_day(datetime.date(2026, 12, 11))  # Friday
    assert not market_hours.is_trading_day(datetime.date(2026, 12, 12))  # Saturday
    assert not market_hours.is_trading_day(datetime.date(2026, 12, 13))  # Sunday


def test_exchange_holidays_do_not_trade():
    assert not market_hours.is_trading_day(datetime.date(2026, 12, 25))  # Christmas
    assert not market_hours.is_trading_day(datetime.date(2026, 11, 26))  # Thanksgiving


def test_market_is_open_only_during_the_session():
    assert not market_hours.is_open(ny(2026, 12, 11, 9, 29))
    assert market_hours.is_open(ny(2026, 12, 11, 9, 30))
    assert market_hours.is_open(ny(2026, 12, 11, 15, 59))
    assert not market_hours.is_open(ny(2026, 12, 11, 16, 0))


def test_early_close_days_end_at_one_pm():
    # The day after Thanksgiving closes at 13:00.
    assert market_hours.is_open(ny(2026, 11, 27, 12, 59))
    assert not market_hours.is_open(ny(2026, 11, 27, 13, 0))


def test_friday_evening_news_is_measured_from_monday_open():
    assert as_ny(market_hours.next_open(ny(2026, 12, 11, 18, 0))) == datetime.datetime(2026, 12, 14, 9, 30)


def test_news_before_christmas_waits_for_the_next_open_after_the_holiday():
    # Thursday 24 Dec closes early, Friday 25 Dec is a holiday -> Monday 28 Dec.
    assert as_ny(market_hours.next_open(ny(2026, 12, 24, 14, 0))) == datetime.datetime(2026, 12, 28, 9, 30)


def test_next_open_during_the_session_is_the_next_morning():
    assert as_ny(market_hours.next_open(ny(2026, 12, 10, 11, 0))) == datetime.datetime(2026, 12, 11, 9, 30)


def test_previous_close_skips_the_weekend():
    assert as_ny(market_hours.previous_close(ny(2026, 12, 14, 9, 30))) == datetime.datetime(2026, 12, 11, 16, 0)


def test_previous_close_respects_early_close():
    assert as_ny(market_hours.previous_close(ny(2026, 11, 28, 10, 0))) == datetime.datetime(2026, 11, 27, 13, 0)


def test_next_trading_day_skips_weekend_at_the_same_time():
    assert as_ny(market_hours.same_time_next_trading_day(ny(2026, 12, 11, 10, 0))) == datetime.datetime(
        2026, 12, 14, 10, 0
    )


def test_next_trading_day_is_capped_at_an_early_close():
    # Wednesday 15:00 -> Thursday 24 Dec closes at 13:00, so 13:00 is the latest price.
    assert as_ny(market_hours.same_time_next_trading_day(ny(2026, 12, 23, 15, 0))) == datetime.datetime(
        2026, 12, 24, 13, 0
    )
