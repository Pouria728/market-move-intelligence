"""The AI against a simple guess: always calling the more common direction."""

from app import impact


def move(call, right):
    return {"Call": call, "Outcome": "Confirmed" if right else "Against Call"}


def test_guess_is_the_more_common_direction():
    # 3 bearish calls right (went down), 1 bullish call wrong (went down),
    # 1 bullish call right (went up): 4 down, 1 up.
    moves = [move("Bearish", True)] * 3 + [move("Bullish", False), move("Bullish", True)]
    b = impact.naive_baseline(moves)
    assert (b["Went_Up"], b["Went_Down"]) == (1, 4)
    assert b["Guess"] == "down" and b["Guess_Right"] == 4
    assert b["AI_Right"] == 4
    assert (b["AI_Wins_When_Different"], b["AI_Losses_When_Different"]) == (1, 1)


def test_inconclusive_and_neutral_moves_are_left_out():
    moves = [move("Bullish", True), {"Call": "Neutral", "Outcome": "Confirmed"}, {"Call": "Bearish", "Outcome": "Inconclusive"}]
    assert impact.naive_baseline(moves)["Decisive"] == 1


def test_too_few_clear_moves_gives_no_verdict():
    assert impact.naive_baseline([move("Bullish", True)] * 9)["Verdict"] == "too_few"
    assert impact.naive_baseline([])["Verdict"] == "too_few"


def test_clearly_better_only_when_disagreements_go_its_way():
    # 20 moves went up (guess = up). The AI called 12 of them... and also
    # called "down" 8 times on moves that went down - beating the guess on all 8.
    moves = [move("Bullish", True)] * 20 + [move("Bearish", True)] * 8
    b = impact.naive_baseline(moves)
    assert b["Guess"] == "up" and b["AI_Wins_When_Different"] == 8
    assert b["Verdict"] == "better"


def test_matching_the_guess_is_not_better():
    # The real Bitcoin case: AI 32 of 51, guess 32 of 51, 9 wins / 9 losses.
    moves = (
        [move("Bearish", True)] * 23 + [move("Bullish", True)] * 9
        + [move("Bullish", False)] * 9 + [move("Bearish", False)] * 10
    )
    b = impact.naive_baseline(moves)
    assert b["Guess_Right"] == b["AI_Right"] == 32
    assert b["Verdict"] == "not_clearly"


def test_clearly_worse_when_it_keeps_fighting_the_trend():
    moves = [move("Bearish", True)] * 4 + [move("Bullish", False)] * 10
    assert impact.naive_baseline(moves)["Verdict"] == "worse"
