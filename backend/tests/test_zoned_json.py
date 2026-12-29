"""Times without a zone were read as the visitor's own local time."""
import datetime
import json

from app.zoned_json import ZonedJSONResponse


def sent(content):
    return json.loads(ZonedJSONResponse(content).body)


def test_a_local_time_leaves_with_its_zone_and_is_the_same_moment():
    local = datetime.datetime(2026, 7, 1, 15, 30)
    out = sent({"rows": [{"Event_Time": local.isoformat()}]})["rows"][0]["Event_Time"]
    parsed = datetime.datetime.fromisoformat(out)
    assert parsed.tzinfo is not None
    assert parsed == local.astimezone()


def test_everything_else_is_left_alone():
    same = {"As_Of_UTC": "2026-12-29T18:04:46", "time": "2026-12-29T18:04:46+01:00", "Date": "2026-12-29",
            "title": "At 2026-12-29T18:04:46 it moved", "n": 1.5, "none": None}
    assert sent(same) == same
