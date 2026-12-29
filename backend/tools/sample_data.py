"""Made-up data, so a fresh clone shows a working site.

Nothing here is real: prices are a random walk with a fixed seed and every
text says it is a sample. Some headlines are followed by a jump the walk was
given on purpose, so the measurement has something to find.
"""
import datetime
import json
import random

from app import market_hours

DAYS = 75
STEP = datetime.timedelta(minutes=15)
# start value, ordinary wobble per step
CRYPTO = {"BTC": (50000, 0.0016), "ETH": (2000, 0.0018)}
STOCKS = {"NVDA": (100, 0.0028), "SOX": (5000, 0.0018), "QQQ": (500, 0.0010), "SP500": (6000, 0.0007), "NASDAQ": (20000, 0.0010)}
RATES = {"VIX": (18, 0.004), "US10Y": (4.2, 0.0008), "US3M": (4.0, 0.0002)}
KINDS = ["Regulation / Political", "Corporate Deal", "Macro / Fed", "Market Structure", "Earnings"]


def _headlines(rng, start, now):
    rows = []
    for symbol in ("BTC", "NVDA"):
        # A calm stretch first: the size of an ordinary move is learned from it.
        moment = start + datetime.timedelta(days=40)
        while True:
            if symbol == "NVDA" and not _open(moment):  # its sample has regular-hours prices only
                moment = market_hours.next_open(moment) + datetime.timedelta(hours=rng.uniform(0.5, 4))
            if moment > now - datetime.timedelta(minutes=20):
                break
            jump = rng.choice([0, 0, 0, 0.07, -0.07])
            tone = "Bullish" if jump > 0 else "Bearish" if jump < 0 else rng.choice(["Bullish", "Bearish", "Neutral", "Mixed"])
            if jump and rng.random() < 0.3:  # the AI is wrong sometimes
                tone = "Bearish" if tone == "Bullish" else "Bullish"
            rows.append({"symbol": symbol, "time": moment.replace(microsecond=0), "jump": jump, "tone": tone, "kind": rng.choice(KINDS)})
            moment += datetime.timedelta(hours=rng.uniform(26, 50))
    return rows


def _walk(rng, value, wobble, times, jumps=()):
    waiting = sorted(jumps)
    for moment in times:
        value *= 1 + rng.gauss(0, wobble)
        while waiting and waiting[0][0] < moment:
            value *= 1 + waiting.pop(0)[1]
        yield moment, value


def _open(moment):
    return market_hours.is_open(moment)


def _mood(symbol, name, now):
    text = f"Sample text: this is where the AI explains in plain words what is happening around {name}."
    return (
        symbol, "Sample mood", text, "Sample text: this is where it says why the price is moving.",
        "Sample text.", "Sample text: the wider world around this asset.", "Sample risk", "Sample opportunity",
        "Sample item to watch", "Sample text.", 0.6, now, "Mixed",
        json.dumps([{"text": "Sample risk", "status": "new"}]),
        json.dumps([{"text": "Sample opportunity", "status": "ongoing"}]),
        json.dumps({"base": {}, "better": {"trigger": "Sample event that could help"}, "worse": {"trigger": "Sample event that could hurt"}}),
        json.dumps([{"when": "", "item": "Sample item to watch", "good_sign": "Sample good sign", "bad_sign": "Sample bad sign"}]),
    )


def fill(connection, now=None):
    rng = random.Random(7)
    now = (now or datetime.datetime.now()).replace(microsecond=0)
    start = now - datetime.timedelta(days=DAYS)
    times = [now - STEP * i for i in range(int(datetime.timedelta(days=DAYS) / STEP), -1, -1)]
    session = [t for t in times if _open(t)]
    headlines = _headlines(rng, start, now)

    prices, indicators = [], []
    for symbol, (value, wobble) in {**CRYPTO, **STOCKS, **RATES}.items():
        jumps = [(h["time"], h["jump"]) for h in headlines if h["symbol"] == symbol and h["jump"]]
        target = prices if symbol in ("BTC", "NVDA") else indicators
        for moment, price in _walk(rng, value, wobble, times if symbol in CRYPTO else session, jumps):
            target.append((symbol, round(price, 4), moment))

    signals = [
        (
            h["symbol"], h["tone"], rng.choice(["High", "Medium", "Low"]),
            "Sample text: one plain sentence about the news.", h["time"], "Sample text.", "Sample text.",
            str(round(rng.uniform(0.55, 0.9), 2)), "Sample text.", "Sample text.",
            f"https://example.com/sample/{i}", "Sample source", f"Sample headline {i} (made up)", h["time"], h["kind"],
        )
        for i, h in enumerate(headlines, 1)
    ]

    cursor = connection.cursor()
    cursor.fast_executemany = True
    connection.autocommit = False
    cursor.executemany("INSERT INTO dbo.Market_Prices (Asset_Symbol, Price, Record_Time, Source) VALUES (?, ?, ?, 'sample')", prices)
    cursor.executemany("INSERT INTO dbo.Macro_Indicators (Indicator_Symbol, Value, Record_Time, Source) VALUES (?, ?, ?, 'sample')", indicators)
    cursor.fast_executemany = False
    cursor.executemany(
        """INSERT INTO dbo.Market_Signals (Asset_Symbol, Sentiment, Importance, Summary, Record_Time, Short_Term_View,
               Long_Term_View, Confidence, Analyst_Summary, Market_Narrative, Source_URL, Source_Name, Article_Title,
               Published_Time, News_Type) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        signals,
    )
    cursor.executemany(
        """INSERT INTO dbo.Market_Mood (Asset_Symbol, Market_Mood, What_Happened, Why_It_Matters, Short_Term_View,
               Long_Term_View, Biggest_Risk, Biggest_Opportunity, What_To_Watch_Next, Market_Lesson, Confidence,
               Record_Time, Mood_Sentiment, Risks_JSON, Opportunities_JSON, Scenarios_JSON, Watch_Items_JSON)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [_mood("BTC", "Bitcoin", now), _mood("NVDA", "NVIDIA", now)],
    )
    connection.commit()
    connection.autocommit = True
