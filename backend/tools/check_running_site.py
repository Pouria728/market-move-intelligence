"""Ask a running site for its page and every kind of answer it needs.

    python backend/tools/check_running_site.py http://localhost:8088

Parts that come from outside services may be empty, but nothing may fail.
"""
import json
import sys
import urllib.request

BASE = sys.argv[1].rstrip("/")
PER_ASSET = ["detail", "price-history", "price-stats", "track-record", "weekly-highlights", "week-breakdown", "today-check", "news-types", "alignment", "stories", "neighbours", "mood-track-record"]


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=60) as answer:
        return answer.read()


problems = []
if b'id="root"' not in get("/"):
    problems.append("the page itself is missing")

overview = json.loads(get("/api/dashboard/overview"))
if {row["Asset_Symbol"] for row in overview} != {"BTC", "NVDA"}:
    problems.append("the overview does not hold both assets")

for path in ("/api/events/upcoming", "/api/spillover/nvidia-to-bitcoin", "/api/macro/latest", "/api/method", "/api/glossary"):
    try:
        json.loads(get(path))
    except Exception as error:
        problems.append(f"{path}: {error}")

for asset in ("BTC", "NVDA"):
    for name in PER_ASSET:
        path = f"/api/assets/{asset}/{name}"
        try:
            json.loads(get(path))
        except Exception as error:  # report them all, not just the first
            problems.append(f"{path}: {error}")

for asset in json.loads(get("/api/method"))["Assets"]:
    print(f"{asset['Symbol']}: {asset['Headlines']} headlines, {asset['Clear_Moves']} clear moves")
    if not asset["Clear_Moves"]:
        problems.append(f"{asset['Symbol']}: no headline was judged")

print("\n".join(["Problems:"] + problems) if problems else "The site works")
sys.exit(bool(problems))
