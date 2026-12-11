"""Where did the AI get that? Claims matched to the headline they came from."""

import datetime

from app import claim_sources as cs


def h(title, summary=""):
    return {
        "Article_Title": title,
        "Summary": summary,
        "Source_Name": "Feed",
        "Source_URL": "https://example.com/" + title[:10].replace(" ", "-"),
        "Published_Time": datetime.datetime(2026, 12, 11, 12, 0),
    }


HEADLINES = [
    h("TSMC's November sales jump as AI chip demand stays strong"),
    h("Nscale pauses work on data center after cash crunch"),
    h("Washington judge rules Coinbase staking is not a security"),
    h("Nvidia unveils new gaming laptop chips"),
]


def test_claim_gets_the_headline_it_came_from():
    found = cs.best_sources(["Strong sales at manufacturing partner TSMC show chip demand remains robust."], HEADLINES, "NVDA")
    assert found[0]["title"].startswith("TSMC")


def test_each_claim_is_matched_on_its_own():
    found = cs.best_sources([
        "Customers could delay purchases if they struggle to raise cash for data center buildouts.",
        "A federal judge ruled that Coinbase staking is not a security.",
    ], HEADLINES, "BTC")
    assert found[0]["title"].startswith("Nscale")
    assert found[1]["title"].startswith("Washington judge")


def test_no_weak_matches():
    found = cs.best_sources(["Hardware wallet security flaws spark panic among holders."], HEADLINES, "BTC")
    assert found == [None]


def test_the_assets_own_name_does_not_count_as_a_match():
    found = cs.best_sources(["Nvidia shares slid."], [h("Nvidia unveils new gaming laptop chips")], "NVDA")
    assert found == [None]


def test_sentences_keep_abbreviations_together():
    parts = cs.sentences("The U.S. Senate questioned Huang on Dec. 11 about chip sales. Nvidia Corp. pledged tighter controls.")
    assert parts == [
        "The U.S. Senate questioned Huang on Dec. 11 about chip sales.",
        "Nvidia Corp. pledged tighter controls.",
    ]
