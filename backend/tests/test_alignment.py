"""Do the news, the mood and the money agree - and when they don't, is there
always a plain line explaining how that usually happens?"""
import pytest

from app.alignment import _sentence


def part(lean):
    return {"Lean": lean}


@pytest.mark.parametrize("news,crowd,money", [
    ("bad", None, "in"),
    ("good", None, "out"),
    (None, "fearful", "in"),
    (None, "greedy", "out"),
    ("bad", "greedy", None),
    ("good", "fearful", None),
    ("bad", None, "flat"),
])
@pytest.mark.parametrize("symbol", ["BTC", "NVDA"])
def test_every_mismatch_comes_with_a_reason(symbol, news, crowd, money):
    kind, sentence, why = _sentence(symbol, part(news), part(crowd), part(money))
    assert kind == "mismatch"
    assert sentence and why
    assert "%" not in why


def test_fear_score_reason_only_for_bitcoin():
    _, _, btc = _sentence("BTC", None, part("fearful"), part("in"))
    _, _, nvda = _sentence("NVDA", None, part("fearful"), part("in"))
    assert "fear score" in btc
    assert "fear score" not in nvda


def test_agreement_has_no_reason():
    kind, sentence, why = _sentence("BTC", part("bad"), part("fearful"), part("out"))
    assert kind == "agree" and why is None
    assert sentence.startswith("The news, the mood and the money all lean")


def test_nothing_clear():
    kind, _, why = _sentence("NVDA", part(None), part(None), part(None))
    assert kind == "unclear" and why is None


def test_barely_moved_names_its_time_window():
    # The card's headline number is a 24-hour change; this sentence must say
    # which stretch it means, or "barely moved" next to "-2%" looks wrong.
    _, nvda, _ = _sentence("NVDA", part("bad"), None, {"Lean": "flat", "When": "today so far"})
    _, btc, _ = _sentence("BTC", part("good"), None, part("flat"))
    assert nvda.endswith("barely moved today so far.")
    assert btc.endswith("barely moved in the last 24 hours.")
