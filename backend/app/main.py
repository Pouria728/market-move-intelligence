import contextlib
import datetime
import json
import logging
import threading
import time

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from . import market_hours
from .zoned_json import ZonedJSONResponse
from . import alignment, claim_sources, leverage, method, watch_followup, config, crowd_mood, db, events, fundamentals, glossary, impact, just_happened, macro, money_flow, neighbours, news_types, sentiment_index, similar, spillover, stories, week_breakdown

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dashboard_api")



def _keep_measurements_warm() -> None:
    """Background loop: rebuild the shared measurements a little before the
    one-minute cache runs out, so page loads read ready-made results."""
    while True:
        try:
            impact.refresh_caches()
        except Exception:  # a database hiccup must not kill the loop
            logging.getLogger(__name__).exception("warming measurements failed")
        time.sleep(max(impact.NEWS_IMPACT_CACHE_SECONDS - 15, 15))


@contextlib.asynccontextmanager
async def _lifespan(_app):
    threading.Thread(target=_keep_measurements_warm, name="measurement-warmer", daemon=True).start()
    yield


app = FastAPI(title="BTC-NVDA Dashboard API", version="0.1.0", lifespan=_lifespan, default_response_class=ZonedJSONResponse)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if config.CORS_ORIGINS == "*" else [o.strip() for o in config.CORS_ORIGINS.split(",")],
    allow_methods=["GET"],
    allow_headers=["*"],
)
# The full headline history is a few MB of JSON; compressed it is a fraction.
app.add_middleware(GZipMiddleware, minimum_size=1000)


def _validate_symbol(symbol: str) -> str:
    upper = symbol.upper()
    if upper not in config.ALLOWED_ASSETS:
        raise HTTPException(status_code=404, detail=f"Unknown asset symbol '{symbol}'.")
    return upper


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    # A DB hiccup (SQL Server restart, driver issue, etc.) should surface as a
    # clean 503 instead of a raw stack trace leaking to the browser.
    logger.exception("Unhandled error for %s", request.url)
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=503,
        content={"detail": "Dashboard data is temporarily unavailable. Please try again shortly."},
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/dashboard/overview")
def get_overview():
    """One row per asset: current price, 24h stats, and the latest market mood."""
    rows = db.fetch_all("SELECT * FROM dbo.vw_Dashboard_AssetOverview ORDER BY Asset_Symbol")
    return [{**row, **_mood_drift(row), **_market_status(row)} for row in rows]


def _to_datetime(value):
    if isinstance(value, datetime.datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.datetime.fromisoformat(value)
        except ValueError:
            return None
    return None


def _market_status(row: dict) -> dict:
    """NVIDIA only trades in New York market hours; Bitcoin never closes."""
    if row.get("Asset_Symbol") != "NVDA":
        return {"Market_Open": None}
    return market_hours.market_status(datetime.datetime.now())


def _mood_drift(row: dict) -> dict:
    """How far the price has moved since the AI wrote the current summary.

    The summary's own numbers ("up 0.6% today", "near $130") are true when
    written but go stale - the page uses this to say so plainly instead of
    letting old text contradict the live price next to it. Price at the
    summary = last recorded price at or before it (within 2 hours)."""
    mood_time = _to_datetime(row.get("Mood_Record_Time"))
    current = row.get("Current_Price")
    if mood_time is None or current is None:
        return {"Price_At_Mood": None, "Change_Since_Mood_Percent": None}
    found = db.fetch_one(
        """
        SELECT TOP 1 Price
        FROM dbo.Market_Prices
        WHERE Asset_Symbol = ?
          AND Record_Time <= ? AND Record_Time >= DATEADD(HOUR, -2, ?)
        ORDER BY Record_Time DESC
        """,
        (row.get("Asset_Symbol"), mood_time, mood_time),
    )
    then = float(found["Price"]) if found and found.get("Price") else None
    if not then:
        return {"Price_At_Mood": None, "Change_Since_Mood_Percent": None}
    return {
        "Price_At_Mood": then,
        "Change_Since_Mood_Percent": round((float(current) - then) / then * 100, 2),
    }


@app.get("/api/assets/{symbol}/price-history")
def get_price_history(
    symbol: str,
    hours: int = Query(24 * 30, ge=1, le=24 * 365, description="Hours of history to return"),
):
    upper = _validate_symbol(symbol)
    return db.fetch_all(
        """
        SELECT Asset_Symbol, Price, Record_Time
        FROM dbo.vw_Dashboard_PriceHistory
        WHERE Asset_Symbol = ?
          AND Record_Time >= DATEADD(HOUR, ?, GETDATE())
        ORDER BY Record_Time ASC
        """,
        (upper, -hours),
    )


@app.get("/api/assets/{symbol}/price-stats")
def get_price_stats(
    symbol: str,
    hours: int = Query(24, ge=1, le=24 * 30, description="Hours of history to aggregate over"),
):
    """Avg/Max/Min price and tick count over a caller-chosen window, instead
    of the fixed 24h window baked into vw_Dashboard_AssetOverview - lets the
    frontend offer a 24h/7d/30d toggle on top of the same raw price ticks."""
    upper = _validate_symbol(symbol)
    row = db.fetch_one(
        """
        SELECT
            AVG(Price) AS Avg_Price,
            MAX(Price) AS Max_Price,
            MIN(Price) AS Min_Price,
            COUNT(*) AS Price_Records
        FROM dbo.Market_Prices
        WHERE Asset_Symbol = ?
          AND Record_Time >= DATEADD(HOUR, ?, GETDATE())
        """,
        (upper, -hours),
    )
    return row


@app.get("/api/assets/{symbol}/detail")
def get_asset_detail(symbol: str):
    upper = _validate_symbol(symbol)
    row = db.fetch_one(
        "SELECT * FROM dbo.vw_Dashboard_AssetDetail WHERE Asset_Symbol = ?",
        (upper,),
    )

    if row is None:
        raise HTTPException(status_code=404, detail=f"No detail data available yet for '{upper}'.")

    return {**row, **_structured_mood(upper, row.get("Mood_Record_Time")), **_mood_drift(row), **_market_status(row)}


def _parse_json(text):
    if not text:
        return None
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _structured_mood(symbol: str, mood_record_time) -> dict:
    """The structured parts of the mood summary (risks/opportunities tagged
    new or ongoing, base/better/worse scenarios with their triggers, dated
    watch items, what changed). Taken from the same Market_Mood row the
    detail view shows, so the sections never mix two different summaries.
    Older summaries don't have them; the fields are then null and the page
    keeps showing those summaries the old way."""
    mood = None
    if isinstance(mood_record_time, str):
        # db.fetch_one hands datetimes back as ISO text (6 decimal places),
        # which SQL Server's DATETIME won't parse - turn it back first.
        try:
            mood_record_time = datetime.datetime.fromisoformat(mood_record_time)
        except ValueError:
            mood_record_time = None
    if mood_record_time is not None:
        # CAST: DATETIME keeps milliseconds in 1/300 s steps (.207 is really
        # .20667), but the parameter arrives as DATETIME2 (.2070000), so a
        # plain "=" missed every summary saved at a millisecond not ending in
        # 0 and the page fell back to the old layout for it.
        mood = db.fetch_one(
            """
            SELECT TOP 1 Risks_JSON, Opportunities_JSON, Scenarios_JSON, Watch_Items_JSON,
                   What_Changed, Case_For_Up, Case_For_Down
            FROM dbo.Market_Mood
            WHERE Asset_Symbol = ? AND Record_Time = CAST(? AS DATETIME) AND Is_Excluded = 0
            ORDER BY ID DESC
            """,
            (symbol, mood_record_time),
        )
    mood = mood or {}
    return {
        "Mood_Risks": _parse_json(mood.get("Risks_JSON")),
        "Mood_Opportunities": _parse_json(mood.get("Opportunities_JSON")),
        "Mood_Scenarios": _parse_json(mood.get("Scenarios_JSON")),
        "Mood_Watch_Items": _parse_json(mood.get("Watch_Items_JSON")),
        "Mood_What_Changed": mood.get("What_Changed") or None,
        "Mood_Case_For_Up": mood.get("Case_For_Up") or None,
        "Mood_Case_For_Down": mood.get("Case_For_Down") or None,
    }


@app.get("/api/assets/{symbol}/news-impact")
def get_news_impact(
    symbol: str,
    limit: int = Query(20, ge=1, le=10000),
):
    """For each recent news signal: the real price right before it, 1h and
    24h later, the actual percent move, and whether that move Confirmed or
    went Against the AI's Bullish/Bearish call. The news history views ask
    for the whole history (high limit) so their filters search every headline."""
    upper = _validate_symbol(symbol)
    return impact.build_news_impact(upper, limit)


@app.get("/api/assets/{symbol}/track-record")
def get_track_record(symbol: str):
    """How often the AI's Bullish/Bearish calls have actually been confirmed
    by real price movement, across every signal on record for this asset."""
    upper = _validate_symbol(symbol)
    return impact.compute_track_record(upper)


@app.get("/api/assets/{symbol}/mood-track-record")
def get_mood_track_record(symbol: str):
    """Same idea as /track-record, but for the overall Market Mood snapshot's
    own Mood_Sentiment + Mood_Confidence - the number shown at the top of the
    dashboard - rather than per-headline signals."""
    upper = _validate_symbol(symbol)
    return impact.compute_mood_track_record(upper)


@app.get("/api/assets/{symbol}/weekly-highlights")
def get_weekly_highlights(
    symbol: str,
    days: int = Query(7, ge=1, le=30),
    limit: int = Query(5, ge=1, le=20),
):
    """The headlines from the last `days` days that moved price the most
    (after benchmark adjustment) - this week's biggest news-driven moves."""
    upper = _validate_symbol(symbol)
    return impact.build_weekly_highlights(upper, days=days, top_n=limit)


@app.get("/api/assets/{symbol}/sentiment-index")
def get_sentiment_index(
    symbol: str,
    days: int = Query(30, ge=7, le=90),
):
    """One importance-weighted news-sentiment score per day (-100..+100),
    whether the recent tone is improving or worsening, and how the daily
    tone has lined up with price so far."""
    upper = _validate_symbol(symbol)
    return sentiment_index.build_sentiment_index(upper, days)


@app.get("/api/assets/{symbol}/money-flow")
def get_money_flow(symbol: str):
    """How busy trading is versus this asset's normal, and for BTC whether
    buyers or sellers are doing more of it - each ranked against the same
    window on the previous 20 days."""
    upper = _validate_symbol(symbol)
    return money_flow.build_money_flow(upper)


@app.get("/api/assets/{symbol}/crowd-mood")
def get_crowd_mood(symbol: str):
    """How people feel about the asset right now: the crypto Fear & Greed
    index (BTC) and the bullish share of recent Stocktwits posts, judged
    against that crowd's own normal once enough history exists."""
    upper = _validate_symbol(symbol)
    return crowd_mood.build_crowd_mood(upper)


@app.get("/api/assets/{symbol}/alignment")
def get_alignment(symbol: str):
    """Whether the last day's important news, the crowd's mood and the money
    (buyers vs sellers, or price on real volume) point the same way - one
    plain sentence plus the three readings behind it."""
    upper = _validate_symbol(symbol)
    return alignment.build_alignment(upper)


@app.get("/api/assets/{symbol}/news-types")
def get_news_types(symbol: str):
    """For each kind of headline: how far the asset typically moved beyond
    its peers by the next trading day, and how often that move was big
    enough to be a real reaction - with a significance check."""
    upper = _validate_symbol(symbol)
    return news_types.build_news_types(upper)


@app.get("/api/assets/{symbol}/today-check")
def get_today_check(symbol: str):
    """What today's important headlines are mostly about, and what that kind
    of news has measurably done to the price before."""
    upper = _validate_symbol(symbol)
    return news_types.build_today_check(upper)


@app.get("/api/assets/{symbol}/just-happened")
def get_just_happened(symbol: str):
    """Scheduled events of the last two days: what came out, and how this
    asset reacted in the first hour compared with a normal hour."""
    upper = _validate_symbol(symbol)
    return just_happened.build_just_happened(upper)


@app.get("/api/assets/{symbol}/fundamentals")
def get_fundamentals(symbol: str):
    """Nvidia's reported quarterly results (SEC data) and how the stock
    reacted to past earnings reports. Bitcoin has no company behind it."""
    upper = _validate_symbol(symbol)
    if upper != "NVDA":
        return {"symbol": upper, "quarters": []}
    return fundamentals.build_fundamentals()


@app.get("/api/assets/{symbol}/week-breakdown")
def get_week_breakdown(symbol: str):
    """This week's move split into the whole market, the asset's group
    beyond the market, and the asset's own move beyond its group."""
    upper = _validate_symbol(symbol)
    return week_breakdown.build_week_breakdown(upper)


@app.get("/api/assets/{symbol}/claim-sources")
def get_claim_sources(symbol: str):
    """For each claim in the latest AI summary, the headline it most likely
    came from (or none, when no headline matches clearly)."""
    upper = _validate_symbol(symbol)
    return claim_sources.build_claim_sources(upper)


@app.get("/api/assets/{symbol}/stories")
def get_stories(symbol: str):
    """The 2-3 ongoing stories in this asset's news: when each started,
    whether it is heating up or cooling down, and what its headlines did."""
    upper = _validate_symbol(symbol)
    return stories.build_stories(upper)


@app.get("/api/assets/{symbol}/neighbours")
def get_neighbours(symbol: str):
    """NVDA: news about its customers, suppliers and rivals, and how far
    Nvidia moved against the whole market afterwards."""
    upper = _validate_symbol(symbol)
    return neighbours.build_neighbours(upper)


@app.get("/api/assets/{symbol}/news/{signal_id}/similar")
def get_similar_news(symbol: str, signal_id: int):
    """Has this happened before? The most similar earlier headlines about
    this asset and what the price did after each."""
    upper = _validate_symbol(symbol)
    result = similar.build_similar(upper, signal_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Headline not found")
    return result


@app.get("/api/glossary")
def get_glossary():
    """Plain explanations for every term a reader might not know; the
    frontend underlines them wherever they appear and explains on hover."""
    return glossary.build_glossary()


@app.get("/api/events/upcoming")
def get_upcoming_events():
    """Next scheduled market-moving events (Fed, inflation, jobs, spending,
    Nvidia earnings) with what each asset did the previous times."""
    return events.build_upcoming_events()


@app.get("/api/spillover/nvidia-to-bitcoin")
def get_nvidia_to_bitcoin():
    """When Nvidia clearly moves on its own news, did Bitcoin follow beyond
    what the whole stock market did? One count per independent window."""
    return spillover.build_nvidia_to_bitcoin()


@app.get("/api/macro/latest")
def get_macro_latest(
    hours: int = Query(24, ge=1, le=24 * 30, description="Hours back to compare the current value against"),
):
    """Current snapshot of the rate/broad-market backdrop (S&P 500, Nasdaq,
    VIX, 10-year Treasury yield, 3-month T-bill yield) shared by both assets,
    plus how much each has moved over the last `hours` - the same 24h/7d/30d
    window the per-asset price stats use."""
    return macro.get_latest_snapshot(hours)


@app.get("/api/method")
def get_method():
    """Live numbers for the "How we measure" page: the size a move must pass
    per asset, which peers are subtracted, how far back the data goes, and
    the current counts behind the AI track record."""
    return method.build_method()


@app.get("/api/assets/{symbol}/watch-followup")
def get_watch_followup(symbol: str):
    """What happened to the things earlier AI summaries said to watch: the
    AI's reading (good sign / bad sign / mixed), the real headline it rests
    on - checked to exist - and the measured price move since."""
    upper = _validate_symbol(symbol)
    return watch_followup.build_watch_followup(upper)


@app.get("/api/assets/{symbol}/leverage")
def get_leverage(symbol: str):
    """Borrowed bets on Bitcoin (Binance perpetual futures): open positions,
    the funding fee and the share betting on a rise, each against its usual
    level. Bitcoin only - there is no free equivalent for a stock."""
    upper = _validate_symbol(symbol)
    if upper != "BTC":
        return None
    return leverage.build_leverage()
