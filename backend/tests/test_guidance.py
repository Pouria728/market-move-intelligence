"""Nvidia's own forecast, read from its earnings press releases."""

from app import guidance as g

NEW_STYLE = (
    "Outlook NVIDIA's outlook for the fourth quarter of fiscal 2027, which includes an additional week, "
    "is as follows: Revenue is expected to be $130.0 billion, plus or minus 3%. NVIDIA is not assuming any "
    "Data Center compute revenue from China. GAAP and non-GAAP gross margins are expected to be between "
    "71.0% and 72.0%. GAAP and non-GAAP operating expenses are expected to be approximately $11.0 billion."
)
OLD_STYLE = (
    "Outlook NVIDIA's outlook for the second quarter of fiscal 2027 is as follows: Revenue is expected to be "
    "$91.0 billion, plus or minus 2%. GAAP and non-GAAP gross margins are expected to be 74.9% and 75.0%, "
    "respectively, plus or minus 50 basis points. GAAP and non-GAAP operating expenses are expected to be "
    "approximately $8.5 billion and $8.3 billion, respectively."
)


def test_reads_quarter_revenue_range_and_extra_week():
    o = g.parse_outlook(NEW_STYLE)
    assert (o["fiscalYear"], o["quarter"]) == (2027, 4)
    assert o["revenue"] == 130.0e9 and o["revenuePlusMinusPercent"] == 3.0
    assert o["extraWeek"] is True
    assert (o["grossMarginLow"], o["grossMarginHigh"]) == (71.0, 72.0)


def test_older_wording_uses_the_gaap_margin_plus_or_minus():
    o = g.parse_outlook(OLD_STYLE)
    assert (o["fiscalYear"], o["quarter"]) == (2027, 2)
    assert o["extraWeek"] is False
    # 74.9% is GAAP, 75.0% non-GAAP - not a low-high range.
    assert (o["grossMarginLow"], o["grossMarginHigh"]) == (74.4, 75.4)


def test_text_without_an_outlook_gives_nothing():
    assert g.parse_outlook("NVIDIA announces a new board member.") is None


def test_actual_against_the_forecast_range():
    forecast = {"revenue": 108.0e9, "revenuePlusMinusPercent": 2.0}
    assert g.versus_forecast(115.8e9, forecast) == {"verdict": "above", "differencePercent": 7.2}
    assert g.versus_forecast(109.0e9, forecast)["verdict"] == "within"
    assert g.versus_forecast(105.0e9, forecast)["verdict"] == "below"


def test_nothing_is_requested_without_a_contact_email(monkeypatch):
    monkeypatch.setattr(g.config, "SEC_CONTACT_EMAIL", None)
    monkeypatch.setattr(g, "_checked_at", None)

    def no_network(url):
        raise AssertionError("must not call the SEC without a contact email")

    monkeypatch.setattr(g, "_get", no_network)
    monkeypatch.setattr(g, "_load_cache", lambda: {})
    assert g.refresh() == {}
