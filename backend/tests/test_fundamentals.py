"""The business behind the price: turning SEC filings into quarters."""

import datetime

from app import fundamentals as f


def fact(start, end, val, filed, form="10-Q"):
    return {"start": start, "end": end, "val": val, "filed": filed, "form": form}


def test_fiscal_labels_follow_nvidias_january_year_end():
    assert f.fiscal_label(datetime.date(2026, 10, 25)) == (2027, 3)
    assert f.fiscal_label(datetime.date(2026, 4, 26)) == (2027, 1)
    assert f.fiscal_label(datetime.date(2026, 7, 26)) == (2027, 2)
    assert f.fiscal_label(datetime.date(2026, 1, 25)) == (2026, 4)


def test_three_month_facts_are_quarters_and_year_to_date_is_not():
    rows = [
        fact("2026-07-27", "2026-10-25", 115.8, "2026-12-09"),
        fact("2026-01-26", "2026-10-25", 293.7, "2026-12-09"),   # nine months
    ]
    assert f.quarterly_values(rows) == {"2026-10-25": {"value": 115.8, "filed": "2026-12-09", "form": "10-Q"}}


def test_fourth_quarter_is_full_year_minus_nine_months():
    rows = [
        fact("2025-01-27", "2025-10-26", 147.8, "2025-11-19"),
        fact("2025-01-27", "2026-01-25", 215.9, "2026-02-25", form="10-K"),
    ]
    q = f.quarterly_values(rows)
    assert round(q["2026-01-25"]["value"], 1) == 68.1


def test_per_share_earnings_get_no_derived_fourth_quarter():
    rows = [
        fact("2025-01-27", "2025-10-26", 3.0, "2025-11-19"),
        fact("2025-01-27", "2026-01-25", 4.9, "2026-02-25", form="10-K"),
    ]
    assert f.quarterly_values(rows, additive=False) == {}


def test_latest_filing_wins_when_a_quarter_is_repeated():
    rows = [
        fact("2025-07-28", "2025-10-26", 57.0, "2025-11-19"),
        fact("2025-07-28", "2025-10-26", 57.1, "2026-12-09"),   # restated in a later report
        fact("2025-07-28", "2025-10-26", 99.0, "2026-12-01", form="8-K"),   # not a financial report
    ]
    assert f.quarterly_values(rows)["2025-10-26"]["value"] == 57.1


def facts_for(revenue_by_end, net_by_end):
    def rows(values):
        out = []
        for end, val in values.items():
            e = datetime.date.fromisoformat(end)
            out.append(fact((e - datetime.timedelta(days=90)).isoformat(), end, val, "2026-12-09"))
        return out
    return {"facts": {"us-gaap": {
        "Revenues": {"units": {"USD": rows(revenue_by_end)}},
        "NetIncomeLoss": {"units": {"USD": rows(net_by_end)}},
    }}}


def test_growth_and_margins_newest_first():
    facts = facts_for(
        {"2025-10-26": 50.0, "2026-07-26": 90.0, "2026-10-25": 100.0},
        {"2026-10-25": 56.0},
    )
    latest = f.build_quarters(facts)[0]
    assert latest["label"] == "Q3 fiscal 2027"
    assert latest["growthYearPercent"] == 100.0
    assert latest["growthQuarterPercent"] == 11.1
    assert latest["netMarginPercent"] == 56.0
    assert latest["grossMarginPercent"] is None      # not reported -> not invented


def test_no_growth_without_the_quarter_a_year_earlier():
    latest = f.build_quarters(facts_for({"2026-10-25": 100.0}, {}))[0]
    assert latest["growthYearPercent"] is None
    assert latest["growthQuarterPercent"] is None
