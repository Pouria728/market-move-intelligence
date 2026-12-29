"""The public demo may only contain what its sources allow. These tests feed
the exporter answers full of things that must not get out, and also read the
files that are really published."""
import json
import re

import pytest

from tools import export_demo

LEAK = "MUST-NOT-LEAK"


def _headline(i, outcome="Inconclusive", **extra):
    return {
        "Signal_ID": i, "Source_Name": "Example News", "Source_URL": "https://example.com/a", "Outcome": outcome,
        "Change_24h_Percent": 1.2, "Sentiment": "Bullish",
        "Article_Title": LEAK, "Summary": LEAK, "Analyst_Summary": LEAK, "Market_Narrative": LEAK,
        "Short_Term_View": LEAK, "Long_Term_View": LEAK, "Story": LEAK, "Price_At_Signal": LEAK,
        "Price_1h_After": LEAK, "Price_24h_After": LEAK, "A_Field_Added_Later": LEAK, **extra,
    }


def _answer(path):
    if "news-impact" in path or "weekly-highlights" in path:
        return [_headline(1), _headline(2, Source_URL="javascript:alert(1)")]
    if path == "/api/dashboard/overview":
        return [{"Asset_Symbol": "BTC", "Change_24h_Percent": 1.0, "Current_Price": LEAK, "Market_Mood": LEAK}]
    if path == "/api/events/upcoming":
        return {"events": [{"kind": "fed", "title": "Fed", "history": {"BTC": None, "NVDA": {"cases": 1, "x": LEAK}}}]}
    if "crowd-mood" in path:
        return {"Fear_Greed": {"Value": 12}, "Stocktwits": {"Bullish_Percent": LEAK}}
    if "news-types" in path:
        return {"Moves": 3, "Kinds": [{"Category": "Regulation", "Biggest": {"Title": LEAK}}]}
    return {"anything": LEAK}


def test_nothing_outside_the_allow_list_gets_out():
    files = export_demo.build(_answer)
    assert LEAK not in json.dumps(files)
    assert files["news-BTC.json"]["rows"][0]["Source_Name"] == "Example News"


def test_only_web_links_are_published():
    rows = export_demo.build(_answer)["news-BTC.json"]["rows"]
    assert [row["Source_URL"] for row in rows] == ["https://example.com/a", None]


def test_every_graded_headline_is_published_however_old():
    rows = [_headline(i) for i in range(400)] + [_headline(900, "Confirmed"), _headline(901), _headline(902, "Against Call")]
    ids = [row["Signal_ID"] for row in export_demo.pick_headlines(rows)]
    assert len(ids) == export_demo.NEWEST_HEADLINES + 2
    assert ids[-2:] == [900, 902]


def _keys(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from _keys(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _keys(inner)


@pytest.mark.parametrize("name", ["snapshot.json", "news-BTC.json", "news-NVDA.json"])
def test_the_published_files_hold_nothing_restricted(name):
    text = (export_demo.OUT / name).read_text(encoding="utf-8")
    blocked = re.compile(r"title$|summary|narrative|_view$|^price|_price$|volume|stocktwits|^story", re.I)
    allowed = {"title"}  # the name of a scheduled event ("Fed interest-rate decision")
    assert {k for k in _keys(json.loads(text)) if blocked.search(k)} <= allowed | {"Price_Moves", "Prices_Since"}
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", text)
