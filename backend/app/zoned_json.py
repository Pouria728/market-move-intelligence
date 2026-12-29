"""Every time that leaves the API says which time zone it is in.

The database and the measurements use this computer's local time without
saying so. A browser reads such a time as its own local time, so a visitor in
another country (or a server set to UTC) got "1 hour ago" for a price from a
moment ago. Fields ending in _UTC already say what they are.
"""
import datetime
import json
import re
from typing import Any

from fastapi.responses import JSONResponse

_BARE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?")


def with_zone(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: with_zone(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [with_zone(v, key) for v in value]
    if isinstance(value, str) and not key.endswith("_UTC") and _BARE_TIME.fullmatch(value):
        return datetime.datetime.fromisoformat(value).astimezone().isoformat()
    return value


class ZonedJSONResponse(JSONResponse):
    def render(self, content: Any) -> bytes:
        return super().render(with_zone(content))
