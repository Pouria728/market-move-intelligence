"""TSMC's monthly sales are read from the fixed opening of each report."""
from app import tsmc

REPORT = (
    "<p>December 10, 2026 - TSMC today announced its net revenue for November 2026: On a consolidated "
    "basis, revenue for November 2026 was approximately NT$561.91 billion, a decrease of 4.3 percent from "
    "October 2026 and an increase of 63.5 percent from November 2025. Revenue for January through November "
    "2026 totaled NT$5,047.52 billion, an increase of 45.3 percent compared to the same period in 2025.</p>"
)


def test_the_month_sales_and_changes_are_read():
    r = tsmc.parse_report(REPORT)
    assert r["month"] == "2026-11"
    assert r["revenueBillionTwd"] == 561.91
    assert r["changeMonthPercent"] == -4.3     # "a decrease of" is negative
    assert r["changeYearPercent"] == 63.5
    assert r["yearToDateChangePercent"] == 45.3


def test_thousands_separators_in_billions():
    r = tsmc.parse_report(REPORT.replace("NT$561.91 billion", "NT$1,061.91 billion"))
    assert r["revenueBillionTwd"] == 1061.91


def test_a_filing_that_is_not_a_sales_report_gives_nothing():
    assert tsmc.parse_report("<p>TSMC board approves capital appropriations.</p>") is None
