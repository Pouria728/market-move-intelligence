"""Price forecasts: forbidden in the AI's instructions, impossible in its
answer format, and counted when one slips through anyway."""
import datetime
import json
from pathlib import Path

import pytest

from app import forecast_check

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = json.loads((ROOT / "backend/app/forecast_patterns.json").read_text(encoding="utf-8"))["examples"]
CODE = {
    n["name"]: n["parameters"].get("jsCode", "")
    for n in json.loads((ROOT / "n8n/workflow.json").read_text(encoding="utf-8"))["nodes"]
}


def test_the_counter_agrees_with_the_sites_filter():
    # tests/trust.test.jsx checks the same examples against the site's filter.
    assert [s for s in EXAMPLES["caught"] if not forecast_check.is_price_forecast(s)] == []
    assert [s for s in EXAMPLES["leftAlone"] if forecast_check.is_price_forecast(s)] == []


def test_counts_sentences_in_plain_and_structured_texts_per_day_and_rule():
    before, after = forecast_check.BAN_SINCE - datetime.timedelta(minutes=5), forecast_check.BAN_SINCE
    rows = [
        {"Record_Time": before, "a": "Sales grew. The stock will likely slide.", "b": '[{"text": "Bitcoin is set to climb this week.", "status": "new"}]'},
        {"Record_Time": after, "a": "Sales grew.", "b": None},
    ]
    assert forecast_check.count(rows, ["a", "b"]) == {
        (before.date(), False): {"answers": 1, "sentences": 3, "caught": 2},
        (after.date(), True): {"answers": 1, "sentences": 1, "caught": 0},
    }


@pytest.mark.parametrize("node", ["Build Signal AI Prompt", "Prepare Mood AI Input"])
def test_both_instructions_forbid_price_forecasts(node):
    assert "NO PRICE FORECASTS IN ANY SENTENCE" in CODE[node]


def test_the_answer_format_has_no_field_for_a_forecast():
    asked = CODE["Prepare Mood AI Input"].split("Return this exact JSON structure:")[1].split("Field guidance:")[0]
    assert '"trigger"' in asked
    assert '"base"' not in asked and "short_term_view" not in asked
    assert '"better": { "text"' not in asked and '"worse":  { "text"' not in asked
    assert "Expected short-term impact" not in CODE["Build Signal AI Prompt"]
    # One the model adds anyway is dropped before saving.
    assert "scenarios.base" not in CODE["Parse Mood Output"]
