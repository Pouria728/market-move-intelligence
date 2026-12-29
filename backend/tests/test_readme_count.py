"""The README states how many tests there are. It has said two different
numbers at once before, so the number is checked against the real count."""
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
