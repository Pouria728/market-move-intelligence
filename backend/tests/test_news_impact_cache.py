"""The measured-headline list is built once per asset and shared briefly, so a
page that asks for it from several places at once does the heavy work once."""
import threading
import time

from app import impact


def test_simultaneous_callers_share_one_build(monkeypatch):
    calls = []

    def slow_build(symbol, limit):
        calls.append(symbol)
        time.sleep(0.2)
        return [{"ID": i} for i in range(10)]

    monkeypatch.setattr(impact, "_compute_news_impact", slow_build)
    monkeypatch.setattr(impact, "_impact_cache", {})
    results = []
    threads = [threading.Thread(target=lambda: results.append(impact.build_news_impact("NVDA", 10))) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert calls == ["NVDA"]
    assert all(len(r) == 10 for r in results)


def test_limit_returns_newest_slice_and_assets_are_separate(monkeypatch):
    monkeypatch.setattr(impact, "_compute_news_impact", lambda symbol, limit: [{"S": symbol, "ID": i} for i in range(5)])
    monkeypatch.setattr(impact, "_impact_cache", {})

    assert [e["ID"] for e in impact.build_news_impact("BTC", 2)] == [0, 1]
    assert impact.build_news_impact("NVDA", 1)[0]["S"] == "NVDA"


def test_cache_expires(monkeypatch):
    calls = []
    monkeypatch.setattr(impact, "_compute_news_impact", lambda symbol, limit: calls.append(1) or [])
    monkeypatch.setattr(impact, "_impact_cache", {})
    monkeypatch.setattr(impact, "NEWS_IMPACT_CACHE_SECONDS", -1)  # always expired

    impact.build_news_impact("BTC", 5)
    impact.build_news_impact("BTC", 5)
    assert len(calls) == 2
