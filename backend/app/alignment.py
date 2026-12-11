"""Do the news, the crowd and the money point the same way right now?

Puts three readings the dashboard already has side by side, over roughly
the same stretch of time, and says in one plain sentence whether they agree
- the interesting case being when they don't ("the news is mostly bad, but
buyers have been stronger than usual"). It describes; it never says what
to do.

  News  - important (High/Medium) headlines about the asset in the last 24
          hours, Bullish vs Bearish as the AI tagged them.
  Crowd - BTC: the Crypto Fear & Greed index at its extremes (<= 25 or
          >= 75). Both assets: Stocktwits, but only once its "usual level"
          has been learned - a raw share from that crowd says little.
  Money - BTC: buyers' share of Binance trades vs the same 24 hours on
          earlier days (rank-based band from money_flow). NVDA: there is no
          free buy/sell split, so the price direction over the session,
          and only when trading isn't quieter than usual.

A side that has no clear reading is left out rather than guessed.
"""

import datetime
from typing import Optional

from . import crowd_mood, db, impact, money_flow

NEWS_WINDOW = datetime.timedelta(hours=24)
# Fewer directional headlines than this and the news side has no clear lean.
MIN_DIRECTIONAL_HEADLINES = 4
# Share of directional headlines one way needed to call the news "mostly" so.
NEWS_LEAN = 0.65
# Crypto Fear & Greed bands the index itself labels Extreme / plain Fear and Greed.
FEARFUL_AT_MOST = 25
GREEDY_AT_LEAST = 75


def _part(side: str, lean: Optional[str], reading: str, detail: str) -> dict:
    # lean None = the side has data but no clear direction; it is still shown.
    return {"Side": side, "Lean": lean, "Reading": reading, "Detail": detail}


def _news(symbol: str) -> dict:
    since = datetime.datetime.now() - NEWS_WINDOW  # Market_Signals times are local
    rows = db.fetch_all_raw(
        """
        SELECT Sentiment
        FROM dbo.Market_Signals
        WHERE Asset_Symbol = ?
          AND Importance IN ('High', 'Medium')
          AND COALESCE(Published_Time, Record_Time) >= ?
          AND {filter}
        """.format(filter=impact.RELEVANT_SIGNAL_SQL),
        (symbol, since),
    )
    tones = [impact.normalize_sentiment(r["Sentiment"]) for r in rows]
    good, bad = tones.count("Bullish"), tones.count("Bearish")
    directional = good + bad
    if not rows:
        return _part("News", None, "Quiet", "No important headlines in the last 24 hours")
    detail = f"{bad} bad and {good} good of {len(rows)} important headlines, last 24 hours"
    if directional < MIN_DIRECTIONAL_HEADLINES:
        return _part("News", None, "Too few to say", detail)
    if bad / directional >= NEWS_LEAN:
        return _part("News", "bad", "Mostly bad", detail)
    if good / directional >= NEWS_LEAN:
        return _part("News", "good", "Mostly good", detail)
    return _part("News", None, "Mixed", detail)


def _crowd(symbol: str) -> Optional[dict]:
    mood = crowd_mood.build_crowd_mood(symbol)
    fg = mood.get("Fear_Greed") or {}
    st = mood.get("Stocktwits") or {}
    if fg.get("Available"):
        value = fg["Value"]
        detail = f"Crypto Fear & Greed {value} of 100"
        if value <= FEARFUL_AT_MOST:
            return _part("Crowd", "fearful", fg["Label"], detail)
        if value >= GREEDY_AT_LEAST:
            return _part("Crowd", "greedy", fg["Label"], detail)
    if st.get("Available") and st.get("Baseline_Ready"):
        versus = st.get("Versus_Usual")
        detail = f"{st['Bullish_Percent']}% expect a rise on Stocktwits, usually {st['Usual_Bullish_Percent']}%"
        if versus in ("much_below", "below"):
            return _part("Crowd", "fearful", "More doubtful than usual", detail)
        if versus in ("much_above", "above"):
            return _part("Crowd", "greedy", "More hopeful than usual", detail)
        return _part("Crowd", None, "About as usual", detail)
    if fg.get("Available"):
        return _part("Crowd", None, fg["Label"], f"Crypto Fear & Greed {fg['Value']} of 100")
    if st.get("Available"):
        return _part("Crowd", None, "Still learning what's usual",
                     f"{st['Baseline_Snapshots']} of {st['Baseline_Needed']} Stocktwits readings so far")
    return None


def _money(symbol: str) -> Optional[dict]:
    flow = money_flow.build_money_flow(symbol)
    if not flow.get("Available"):
        return None
    change = flow.get("Price_Change_Percent")
    flat = flow.get("Price_Direction") == "flat"

    if symbol == "BTC":
        side = flow.get("Buy_Side")
        if side is None:
            return None
        detail = (f"buyers {flow['Buy_Share_Percent']:.0f}% of trades vs usual "
                  f"{flow['Usual_Buy_Share_Percent']:.0f}%, last 24 hours")
        if change is not None:
            detail += f", price {change:+.1f}%"
        if side in ("much_above", "above"):
            return _part("Money", "in", "Buyers stronger than usual", detail)
        if side in ("much_below", "below"):
            return _part("Money", "out", "Sellers stronger than usual", detail)
        if flat:
            return _part("Money", "flat", "Price barely moved", detail)
        return _part("Money", None, "Buyers and sellers as usual", detail)

    # NVDA: no free buy/sell split - read the price direction, and only on
    # trading that isn't thinner than usual (a drift on quiet volume says little).
    if change is None:
        return None
    when = "today so far" if flow.get("Window") == "session_so_far" else "last session"
    detail = f"price {change:+.1f}% {when}, trading {flow['Activity_Ratio']:.1f}x the usual amount"
    if flat:
        return {**_part("Money", "flat", "Price barely moved", detail), "When": when}
    quiet = flow.get("Activity_Level") in ("below", "much_below")
    if quiet:
        return _part("Money", None, "Price drifting on quiet trading", detail)
    if change > 0:
        return _part("Money", "in", "Price rising", detail)
    return _part("Money", "out", "Price falling", detail)


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _sentence(symbol: str, news: Optional[dict], crowd: Optional[dict], money: Optional[dict]) -> tuple[str, str, Optional[str]]:
    """(kind, sentence, why) - `why` is one plain line on how such a
    disagreement usually comes about, only for mismatches."""
    name = "Bitcoin" if symbol == "BTC" else "NVIDIA"
    buyers = "buyers have been stronger than usual" if symbol == "BTC" else f"{name}'s price is rising on real trading"
    sellers = "sellers have been stronger than usual" if symbol == "BTC" else f"{name}'s price is falling on real trading"
    n = news["Lean"] if news else None
    c = crowd["Lean"] if crowd else None
    m = money["Lean"] if money else None

    # Disagreements first - they're the reason this line exists.
    if n == "bad" and m == "in":
        return "mismatch", f"The news has mostly been bad, but {buyers}.", (
            "This is common: bad news that people already expected is often already in the price, "
            "and some buyers treat a dip as a chance to buy cheaper.")
    if n == "good" and m == "out":
        return "mismatch", f"The news has mostly been good, but {sellers}.", (
            "This is common: good news that people already expected is often already in the price, "
            "and some holders use it to sell at a better price.")
    if c == "fearful" and m == "in":
        return "mismatch", f"People are fearful, yet {buyers}.", (
            "The fear score looks back over days and weeks, so it is slow to catch a sudden bounce - "
            "and when fear is this high, many nervous sellers have already sold."
            if symbol == "BTC" else
            "Social media posts react to the story of the day, while the price follows what "
            "buyers and sellers actually do.")
    if c == "greedy" and m == "out":
        return "mismatch", f"People are upbeat, yet {sellers}.", (
            "The mood score looks back over days and weeks, so it is slow to catch a sudden drop - "
            "and when people are upbeat, some take their profits."
            if symbol == "BTC" else
            "Social media posts react to the story of the day, while the price follows what "
            "buyers and sellers actually do.")
    if n == "bad" and c == "greedy":
        return "mismatch", "The news has mostly been bad, yet people are more upbeat than usual.", (
            "Many people look past one day's headlines and keep their longer-term view.")
    if n == "good" and c == "fearful":
        return "mismatch", "The news has mostly been good, yet people are fearful.", (
            "Mood takes time to turn: after a long fall, people stay cautious even when the news improves.")
    if n in ("bad", "good") and m == "flat":
        when = (money or {}).get("When") or "in the last 24 hours"
        return "mismatch", f"The news has mostly been {n}, but {name}'s price has barely moved {when}.", (
            "Often the news was already expected, or it is about things that matter later rather than "
            "today - so the price waits.")

    # Agreement: name only the sides that actually lean the same way.
    down = [label for label, hit in (("the news", n == "bad"), ("the mood", c == "fearful"), ("the money", m == "out")) if hit]
    up = [label for label, hit in (("the news", n == "good"), ("the mood", c == "greedy"), ("the money", m == "in")) if hit]
    for sides, word in ((down, "downbeat"), (up, "upbeat")):
        other = up if sides is down else down
        if len(sides) >= 2 and not other:
            lead = "all lean" if len(sides) == 3 else "lean"
            text = f"{_join(sides)} {lead} the same way: {word}."
            return "agree", text[0].upper() + text[1:], None
    return "unclear", "No clear disagreement between the news, the mood and the money right now.", None


def build_alignment(symbol: str) -> dict:
    news, crowd, money = _news(symbol), _crowd(symbol), _money(symbol)
    kind, sentence, why = _sentence(symbol, news, crowd, money)
    parts = [p for p in (news, crowd, money) if p]
    return {
        "Asset_Symbol": symbol,
        "Available": len(parts) >= 2,
        "Kind": kind,
        "Sentence": sentence,
        "Why": why,
        "Parts": parts,
    }
