"""The README states how many tests there are. It has said two different
numbers at once before, so the number is checked against the real count."""
import datetime
import json
import re
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
README = TESTS.parents[1] / "README.md"


def test_readme_states_the_real_number_of_tests(request):
    collected = {Path(str(item.fspath)).name for item in request.session.items}
    everything = {path.name for path in TESTS.glob("test_*.py")}
    if collected != everything or request.config.option.keyword or request.config.option.markexpr:
        pytest.skip("only meaningful when the whole suite runs")

    stated = [int(n) for n in re.findall(r"\b(\d+) (?:unit |backend )?tests\b", README.read_text(encoding="utf-8"))]
    assert stated, "the README no longer says how many tests there are"
    assert set(stated) == {len(request.session.items)}


def test_readme_results_are_the_ones_in_the_published_demo():
    snapshot = json.loads((README.parent / "public/demo/snapshot.json").read_text(encoding="utf-8"))
    assets = snapshot["answers"]["/api/method"]["Assets"]
    total = {k: sum(a[k] for a in assets) for k in ("Headlines", "Clear_Moves", "Right")}
    guess = sum(a["Baseline"]["Guess_Right"] for a in assets)
    taken = datetime.datetime.fromisoformat(snapshot["takenAt"])
    top = README.read_text(encoding="utf-8").split("## Why this exists")[0]

    assert f"{total['Headlines']:,} headlines" in top
    assert f"**{total['Right']} of {total['Clear_Moves']}**" in top
    assert f"**{guess} of {total['Clear_Moves']}**" in top
    assert top.count(f"({taken.day} {taken:%B %Y})") == 2  # a date next to each of them
