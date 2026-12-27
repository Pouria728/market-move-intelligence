"""The n8n mood prompt tells the AI whether the US stock market is open, using
its own copy of the trading calendar. It must not drift from market_hours."""
import datetime
import json
import re
from pathlib import Path

from app import market_hours

WORKFLOW = Path(__file__).resolve().parents[2] / "n8n" / "workflow.json"
# The day the calendar was added to the workflow; earlier dates aren't needed.
SINCE = datetime.date(2026, 12, 24)


def _dates(name: str) -> set[datetime.date]:
    workflow = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    code = next(n for n in workflow["nodes"] if n["name"] == "Prepare Mood AI Input")["parameters"]["jsCode"]
    block = re.search(rf"const {name} = \[(.*?)\]", code, re.S).group(1)
    return {datetime.date.fromisoformat(d) for d in re.findall(r"\d{4}-\d{2}-\d{2}", block)}


def test_workflow_holidays_match_the_site():
    assert _dates("US_HOLIDAYS") == {d for d in market_hours.HOLIDAYS if d >= SINCE}


def test_workflow_early_closes_match_the_site():
    assert _dates("US_EARLY_CLOSES") == {d for d in market_hours.EARLY_CLOSE_DAYS if d >= SINCE}
