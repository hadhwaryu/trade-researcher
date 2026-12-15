"""Street / analyst collector and chance recipe / Statements board wiring."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pandas as pd

from trade_researcher.dataflows.sources import street
from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk import decision as dec_mod
from trade_researcher.desk.signals import Dossier
from trade_researcher.watch.triggers import Trigger
from trade_researcher.watch.verify import Verification


def test_related_links():
    rel = street.related_links("NVDA")
    assert "stocktwits.com/symbol/NVDA" in rel["stocktwits"]
    assert "apewisdom.io/stocks/NVDA" in rel["apewisdom"]
    assert "%24NVDA" in rel["x_search"]


def test_street_fetch_from_yahoo_info(monkeypatch):
    class FakeTicker:
        info = {
            "shortName": "Nvidia",
            "targetMeanPrice": 200.0,
            "targetHighPrice": 250.0,
            "targetLowPrice": 150.0,
            "numberOfAnalystOpinions": 40,
            "recommendationKey": "buy",
            "recommendationMean": 1.8,
            "currentPrice": 100.0,
        }
        upgrades_downgrades = pd.DataFrame(
            [{
                "Firm": "Foo", "Action": "upgraded", "ToGrade": "Overweight", "FromGrade": "Neutral",
                "priceTargetAction": "Raises", "currentPriceTarget": 210.0, "priorPriceTarget": 180.0,
            }],
            index=pd.to_datetime([datetime.now().date()]),
            index=pd.DatetimeIndex([datetime.now() - timedelta(days=7)]),
        )

    used = []

    def wrap(fn, **_kwargs):
        used.append(True)
        return fn()

    monkeypatch.setattr(street, "yf_retry", wrap)
    monkeypatch.setattr(street.yf, "Ticker", lambda t: FakeTicker())
    out = street.fetch("NVDA", price=100.0)
    assert used, "street.fetch must go through yf_retry"
    assert out["available"] and out["label"] == "Bullish"
    assert out["target"] == 200.0 and out["upside"] == 100.0
    assert out["n_analysts"] == 40
    assert out["recommendation_key"] == "Buy"
    assert out["recommendation_mean"] == 1.8
    assert out["target_high"] == 250.0 and out["target_low"] == 150.0
    assert out["upgrades"] >= 1
    act = out["actions"][0]
    assert act["price_target"] == 210.0 and act["prior_target"] == 180.0
    assert act["pt_action"] == "Raises"
    # Prefer lean + upgrades together, not upgrades-only.
    assert "Street" in out["pill"] and "upgrade" in out["pill"]


def test_street_yahoo_unavailable_is_a_gap_not_a_raise(monkeypatch):
    from trade_researcher.dataflows.errors import VendorUnavailableError

    def boom(_fn, **_kwargs):
        raise VendorUnavailableError("Yahoo Finance request failed: Boom")

    monkeypatch.setattr(street, "yf_retry", boom)
    out = street.fetch("NVDA", price=100.0)
    assert out["available"] is False
    assert out["actions"] == []
    assert "Yahoo" in out["note"]
    assert "Boom" in out["note"]


def test_street_empty_yahoo_answer_is_unavailable(monkeypatch):
    monkeypatch.setattr(street, "yf_retry", lambda _fn, **_k: None)
    out = street.fetch("AAPL")
    assert out["available"] is False
    assert "unavailable" in out["note"].lower() or "Yahoo" in out["note"]


def test_chance_recipe_shows_prior_board_judge():
    parts = dec_mod.chance_parts(56, 60, None)
    assert parts["prior"] == 56 and parts["board_delta"] > 0 and parts["p_up"] > 56
    text = dec_mod.chance_recipe_text(parts, "Medium")
    assert "higher 56% of the time" in text
    assert "Sources leaning" in text and "Medium confidence" in text
    assert "Prior 56%" not in text and "board +" not in text


def test_statements_reading_from_trump_trigger():
    d = Dossier("TSLA", "2026-10-07")
    d.blocks["price"] = Block("p", True, {"close": 250.0})
    d.social["apewisdom"] = Feed("ApeWisdom", False, {})
    v = Verification("TSLA", [
        Trigger("TSLA", "Trump (Truth Social)", "Tariffs on EVs next week", "k1",
                at=datetime(2026, 10, 7, tzinfo=UTC),
                url="https://example.com/trump", direction="down"),
    ], {})
    rows = {r.source: r for r in dec_mod.board(d, v)}
    assert "Statements" in rows
    assert rows["Statements"].direction == -1
    assert "Truth · Trump" in rows["Statements"].detail
    dec = dec_mod.decide(d, {}, {"near_probability_pct": 50}, evidence=40, verification=v)
    assert len(dec.statements) == 1
    assert dec.statements[0]["url"] == "https://example.com/trump"
    assert "higher" in dec.chance_recipe and "of the time" in dec.chance_recipe


def test_no_statements_without_trigger():
    d = Dossier("AAPL", "2026-10-07")
    d.blocks["price"] = Block("p", True, {})
    assert "Statements" not in {r.source for r in dec_mod.board(d)}
    assert dec_mod._statement_rows(None) == []


def test_apewisdom_by_subreddit_in_baseline():
    from trade_researcher.dataflows.sources import hype as hype_src

    row = hype_src.ApeRow("BULL", mentions=50, mentions_24h_ago=5,
                          communities=["wallstreetbets", "stocks"],
                          by_community={"wallstreetbets": 40, "stocks": 10})
    board = hype_src.ApeBoard("2026-10-07", {"BULL": row})
    reading = hype_src.baseline("BULL", board)
    assert reading["by_subreddit"]["WSB"] == 40
    assert reading["by_subreddit"]["stocks"] == 10


def test_decide_copies_street_related_threads():
    d = Dossier("NVDA", "2026-10-07")
    d.blocks["price"] = Block("p", True, {"close": 100.0})
    d.blocks["street"] = Block("Street", True, {
        "available": True, "label": "Bullish", "value": 1, "pill": "Street ↑ · +20% to $120 · 1 upgrade",
        "target_text": "$120.00", "upside_text": "+20.0%", "note": "Buy · 42 analysts, Yahoo",
        "n_analysts": 42, "recommendation_key": "Buy", "recommendation_mean": 1.9,
        "target_high_text": "$140.00", "target_low_text": "$90.00",
        "upgrades": 1, "downgrades": 0, "actions": [], "rating_news": [],
        "related": street.related_links("NVDA"),
    })
    d.social["apewisdom"] = Feed("ApeWisdom", True, {
        "available": True, "mentions": 50, "by_subreddit": {"WSB": 40, "stocks": 10},
    })
    d.social["reddit"] = Feed("Reddit", True, {
        "posts": 3,
        "top_threads": [{"subreddit": "stocks", "title": "NVDA earnings", "url": "https://reddit.com/r/stocks/1",
                         "comments": 9, "score": 20}],
    })
    dec = dec_mod.decide(d, {}, {"near_probability_pct": 50}, evidence=40)
    assert dec.street["pill"].startswith("Street")
    assert dec.street["n_analysts"] == 42
    assert dec.street["recommendation_key"] == "Buy"
    assert dec.street["upgrades"] == 1
    assert "stocktwits.com/symbol/NVDA" in dec.related["stocktwits"]
    assert dec.reddit_subs["WSB"] == 40
    assert dec.top_threads[0]["url"].endswith("/1")
    street_row = next(r for r in dec.board if r.source == "Street")
    assert street_row.has_data and "Buy · 42 analysts" in street_row.detail


def test_reddit_board_uses_hot_posts_when_posts_missing():
    d = Dossier("HOT", "2026-10-07")
    d.blocks["price"] = Block("p", True, {})
    d.social["reddit"] = Feed("Reddit", True, {"hot_posts_mentioning": 4, "hot_posts_read": 80})
    rows = {r.source: r for r in dec_mod.board(d)}
    assert rows["Reddit"].has_data
    assert "4 posts" in rows["Reddit"].detail
    assert rows["Reddit"].strength == 0  # loudness only
