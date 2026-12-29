"""Set up an empty database: create it, run every script in backend/sql in
order, and - only when asked and only if it holds no prices - add sample data.

    python -m tools.init_db [--sample]

Used by docker compose. Every script can be run again safely, and existing
rows are never changed by the sample data.
"""
import re
import sys
import time
from pathlib import Path

import pyodbc

from app import config, db

SQL = Path(__file__).resolve().parents[1] / "sql"


def split_batches(script):
    """GO is a separator for tools, not something the server understands."""
    return [b for b in re.split(r"^\s*GO\s*$", script, flags=re.M | re.I) if b.strip()]


def connect(database, wait_seconds=120):
    string = db.CONNECTION_STRING.replace(f"DATABASE={config.DB_NAME};", f"DATABASE={database};")
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            return pyodbc.connect(string, autocommit=True, timeout=5)
        except pyodbc.Error:
            if time.monotonic() > deadline:
                raise
            time.sleep(2)


def main():
    name = config.DB_NAME.replace("]", "]]")
    with connect("master") as server:
        if not server.execute("SELECT DB_ID(?)", config.DB_NAME).fetchval():
            server.execute(f"CREATE DATABASE [{name}]")
            print(f"created database {config.DB_NAME}")

    with connect(config.DB_NAME) as database:
        for path in sorted(SQL.glob("*.sql")):
            for batch in split_batches(path.read_text(encoding="utf-8-sig")):
                database.execute(batch)
            print(f"ran {path.name}")

        if "--sample" in sys.argv:
            from tools import sample_data

            if database.execute("SELECT TOP 1 1 FROM dbo.Market_Prices").fetchval():
                print("prices already there - sample data not added")
            else:
                sample_data.fill(database)
                print("sample data added")


if __name__ == "__main__":
    main()
