"""Catalyst Desk: the figures and flags computed in code, offline."""

from datetime import UTC, datetime, timedelta

from trade_researcher.dataflows.sources import social
from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk import discover
from trade_researcher.desk.schemas import derive
from trade_researcher.desk.signals import Dossier, compute_signals


def _call(*scenarios, conviction=60):
    return {"conviction": conviction, "scenarios": [
        {"name": n, "direction": d, "probability_pct": p, "move_pct": m, "trigger": ""} for n, d, p, m in scenarios]}


def test_derive_weights_moves_and_discounts_confidence():
    out = derive(_call(("a", "up", 60, 10), ("b", "down", 40, -5)), coverage=0.5, implied_move=5.0)
    assert out["expected_move_pct"] == 4.0
    assert out["expected_size_pct"] == 8.0
    assert (out["p_up_pct"], out["p_down_pct"]) == (60, 40)
    assert out["skew"] == "Bullish"
    assert out["confidence"] == 45  # 60 x (0.5 + 0.5 x 0.5)
    assert out["size_vs_options"] == 1.6
    assert out["probabilities_normalized"] is False


def test_derive_scales_probabilities_that_do_not_sum_to_100():
    out = derive(_call(("a", "up", 30, 10), ("b", "down", 30, -10)), coverage=1.0, implied_move=None)
    assert out["probabilities_normalized"] is True
    assert out["scenario_probabilities"] == [50, 50]
    assert out["expected_move_pct"] == 0.0
    assert out["skew"] == "Two-sided"


def test_derive_without_scenarios_is_empty():
    assert derive({"scenarios": []}, 1.0, None) == {}


def _dossier(st=None, price=None, sec=None, earn=None, opt=None, trending=None):
    d = Dossier("TEST", "2026-10-06", trending=trending)
    d.social = {"stocktwits": Feed("StockTwits", True, st or {}), "reddit": Feed("Reddit", True, {"posts": 0})}
    d.blocks = {"price": Block("p", True, price or {}), "sec": Block("s", True, sec or {}),
                "earnings": Block("e", True, earn or {}), "options": Block("o", True, opt or {})}
    compute_signals(d)
    return d


def codes(d):
    return {s.code for s in d.signals}


def test_quiet_catalyst_needs_events_and_little_attention():
    d = _dossier(sec={"material_8k_items": ["1.01 material agreement signed"], "form4_last_10d": 0},
                 earn={"days_to_report": 3}, st={"msgs_per_day": 2})
    assert d.event_score >= 30 and d.attention < 35
    assert "QUIET_CATALYST" in codes(d)


def test_hype_without_event():
    d = _dossier(st={"msgs_per_day": 3000}, trending={"rank": 1, "score": 10, "summary": ""})
    assert d.attention >= 55 and d.event_score == 0
    assert "HYPE_WITHOUT_EVENT" in codes(d)


def test_crowding_and_divergence_flags():
    d = _dossier(st={"bullish": 45, "bearish": 5, "bull_share_labelled": 0.9, "messages": 60},
                 price={"ret_5d_pct": -8})
    assert {"CROWDED_BULLISH", "PRICE_SENTIMENT_DIVERGENCE"} <= codes(d)


def test_options_pricing_more_than_usual_earnings_move():
    d = _dossier(opt={"implied_move_through_earnings_pct": 12.0}, earn={"avg_abs_move_after_report_pct": 6.0})
    assert "OPTIONS_MISPRICING_EARNINGS" in codes(d)


def test_no_flags_on_unavailable_sources():
    d = Dossier("TEST", "2026-10-06")
    d.social = {"stocktwits": Feed("StockTwits", False, note="down")}
    d.blocks = {"price": Block("p", False, note="down")}
    compute_signals(d)
    assert d.signals == [] and d.coverage == 0.0


def test_day_over_days_compares_whole_days():
    now = datetime(2026, 10, 6, 20, tzinfo=UTC)
    # 10 messages in the last day, 10 a day over the four days before: 1.0x.
    times = [now - timedelta(hours=2 * i + 1) for i in range(10)]
    times += [now - timedelta(hours=24) - timedelta(hours=2.4 * (i + 1)) for i in range(40)]
    assert social._day_over_days(sorted(times, reverse=True), now) == 1.0


def test_day_over_days_needs_two_days_of_history():
    now = datetime(2026, 10, 6, 20, tzinfo=UTC)
    times = [now - timedelta(minutes=10 * i) for i in range(100)]
    assert social._day_over_days(times, now) is None


def test_mentions_matches_symbols_not_substrings():
    assert social.mentions("AMD", "Bought $AMD calls")
    assert social.mentions("AMD", "AMD earnings soon")
    assert not social.mentions("AMD", "AMDOCS is a different company")
    assert social.mentions("NVDA", "nvidia keeps going", name="NVIDIA")


def test_reddit_mentions_count_cashtags_and_repeated_symbols(monkeypatch):
    posts = [{"title": "$RKLB to the moon", "selftext": ""},
             {"title": "RKLB and ASTS", "selftext": "ASTS looks good"},
             {"title": "ASTS again", "selftext": "the CEO said"}]
    monkeypatch.setattr(social, "reddit_hot_posts", lambda: posts)
    counts = discover.reddit_mentions({"RKLB", "ASTS", "CEO"})
    assert counts["RKLB"] == 1  # one cashtag; the bare mention appears in only one post
    assert counts["ASTS"] == 2
    assert "CEO" not in counts


def test_themes_prefers_recurring_pairs():
    texts = ["Micron license deal is huge", "the micron license settles it", "micron license again"]
    top = social.themes(texts, exclude=set())
    assert top[0].startswith("micron license")
