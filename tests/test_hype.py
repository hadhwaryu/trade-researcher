"""Hype sources, measurement, ranking and the three-horizon blend."""

from __future__ import annotations

import json

from trade_researcher.dataflows.sources import hype as hype_src
from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk import decision as dec_mod
from trade_researcher.desk.hype import Hype, measure, platforms_from
from trade_researcher.desk.signals import Dossier
from trade_researcher.watch.triggers import Trigger, hype_spikes


def _dossier(ticker="BULL", *, ape=None, st=None, wiki=None, news=None, price=None, yt=None, profile=None):
    d = Dossier(ticker, "2026-10-07")
    if ape is not None:
        d.social["apewisdom"] = Feed("ApeWisdom", True, ape)
    if st is not None:
        d.social["stocktwits"] = Feed("StockTwits", True, st)
    if yt is not None:
        d.social["youtube"] = Feed("YouTube", yt.get("available", True), yt)
    if wiki is not None:
        d.consumer["wikipedia"] = Feed("Wikipedia", True, wiki)
    if news is not None:
        d.blocks["massive_news"] = Block("n", True, news)
    if price is not None:
        d.blocks["price"] = Block("p", True, price)
    if profile is not None:
        d.blocks["profile"] = Block("pr", True, profile)
    return d


def test_apewisdom_row_change_and_snapshot_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(hype_src, "get_config", lambda: {"data_cache_dir": str(tmp_path)})
    row = hype_src.ApeRow("BULL", mentions=105, mentions_24h_ago=3, upvotes=400, rank=1,
                          communities=["wallstreetbets", "stocks"])
    assert row.change_x == 35.0
    board = hype_src.ApeBoard("2026-10-07", {"BULL": row, "QQQ": hype_src.ApeRow("QQQ", mentions=200, mentions_24h_ago=190)})
    assert hype_src.save_snapshot(board) is not None
    # A prior day so baseline has history.
    prior = tmp_path / "hype" / "apewisdom" / "2026-10-06.json"
    prior.parent.mkdir(parents=True, exist_ok=True)
    prior.write_text(json.dumps({"as_of": "2026-10-06", "rows": {"BULL": {"mentions": 4}}}))
    reading = hype_src.baseline("BULL", board, days=7)
    assert reading["mentions"] == 105 and reading["baseline"] == 4 and reading["multiple"] == 26.25
    assert reading["communities"] == ["wallstreetbets", "stocks"]
    # No history: fall back to 24h ago.
    fresh = hype_src.ApeBoard("2026-10-08", {"HTZ": hype_src.ApeRow("HTZ", mentions=40, mentions_24h_ago=8)})
    assert hype_src.baseline("HTZ", fresh)["baseline_source"] == "24h ago (no history yet)"
    assert hype_src.baseline("HTZ", fresh)["multiple"] == 5.0


def test_hype_phases_and_verdicts():
    # Emerging / building: sharp jump, price quiet, several platforms.
    building = _dossier(
        ape={"mentions": 80, "baseline": 8, "multiple": 10, "on_board": True, "communities": ["stocks", "options"],
             "change_24h_x": 4.0},
        st={"msgs_per_day": 40, "last_24h_vs_prior_daily": 3.0, "unique_authors": 35, "top5_author_share": 0.25,
            "bull_share_labelled": 0.7, "messages": 40},
        news={"articles": 3, "net_tone": 0.2},
        price={"ret_5d_pct": 2.0},
    )
    h = measure(building)
    assert h.breadth >= 2 and h.phase in ("Emerging", "Building")
    assert h.verdict == "Real hype, still building" and h.score >= 40

    # Peaking: huge talk, price already extended, crowd one-sided.
    peaking = _dossier(
        ape={"mentions": 200, "baseline": 10, "multiple": 20, "on_board": True, "communities": ["wallstreetbets"],
             "change_24h_x": 2.0},
        st={"msgs_per_day": 200, "last_24h_vs_prior_daily": 4.0, "unique_authors": 50, "top5_author_share": 0.2,
            "bull_share_labelled": 0.95, "messages": 200},
        news={"articles": 5},
        price={"ret_5d_pct": 18.0},
    )
    assert measure(peaking).phase == "Peaking"
    assert measure(peaking).verdict == "Real hype, near its peak"

    # Fading: still elevated vs baseline, but 24h change is down hard.
    fading = _dossier(
        ape={"mentions": 60, "baseline": 10, "multiple": 6, "on_board": True, "change_24h_x": 0.4,
             "communities": ["stocks"]},
        st={"msgs_per_day": 30, "last_24h_vs_prior_daily": 0.5, "unique_authors": 20, "top5_author_share": 0.3,
            "messages": 30},
        price={"ret_5d_pct": 5.0},
    )
    assert measure(fading).phase == "Fading"

    # Pump risk: a few accounts, small float, nothing behind it.
    pump = _dossier(
        ape={"mentions": 40, "baseline": 5, "multiple": 8, "on_board": True, "communities": ["wallstreetbets"]},
        st={"msgs_per_day": 25, "last_24h_vs_prior_daily": 5.0, "unique_authors": 4, "top5_author_share": 0.85,
            "messages": 25},
        price={"ret_5d_pct": 1.0},
        profile={"float": 5_000_000},
    )
    assert measure(pump).verdict == "Pump risk"

    # Quiet / no hype.
    quiet = _dossier(ape={"mentions": 2, "baseline": 2, "multiple": 1.0, "on_board": True},
                     st={"msgs_per_day": 1, "messages": 1}, price={"ret_5d_pct": 0.0})
    assert measure(quiet).verdict == "No hype" and measure(quiet).phase == "Quiet"


def test_platforms_table_shows_each_source():
    d = _dossier(
        ape={"mentions": 105, "baseline": 3, "multiple": 35, "on_board": True, "communities": ["wallstreetbets"]},
        st={"msgs_per_day": 50, "last_24h_vs_prior_daily": 4.0, "unique_authors": 20, "messages": 50},
        yt={"available": True, "videos_last_2d": 8, "videos_prior_5d": 2, "top_titles": ["Why $BULL is flying"]},
        wiki={"avg_daily_7d": 5000, "baseline_daily_90d": 1000, "surge_7d": 5.0},
        news={"articles": 6, "net_tone": 0.3},
    )
    names = [p.name for p in platforms_from(d)]
    assert names == ["ApeWisdom", "StockTwits", "YouTube", "Search interest", "News"]
    ape = platforms_from(d)[0]
    assert ape.elevated and ape.multiple == 35.0


def test_hype_detector_ranks_unusual_talk_above_loud_mega_caps(monkeypatch):
    board = hype_src.ApeBoard("2026-10-07", {
        "BULL": hype_src.ApeRow("BULL", mentions=105, mentions_24h_ago=3, communities=["wallstreetbets"]),
        "QQQ": hype_src.ApeRow("QQQ", mentions=500, mentions_24h_ago=480, communities=["stocks"]),
        "TINY": hype_src.ApeRow("TINY", mentions=2, mentions_24h_ago=1),  # below floor
    })
    monkeypatch.setattr(hype_src, "fetch_apewisdom", lambda *a, **k: board)
    monkeypatch.setattr("trade_researcher.watch.triggers.valid_tickers", lambda: {"BULL", "QQQ", "TINY"})
    spikes = hype_spikes(min_x=3.0, min_mentions=8)
    tickers = [t.ticker for t in spikes]
    assert "BULL" in tickers and "QQQ" not in tickers and "TINY" not in tickers
    assert spikes[0].ticker == "BULL" and spikes[0].weight > 0
    assert isinstance(spikes[0], Trigger) and spikes[0].source == "Hype spike"


def test_horizon_chance_matches_two_week_blend():
    # Hype does not nudge the probability; every horizon uses the same blend.
    assert dec_mod.horizon_chance(56, 0, None) == dec_mod.two_week_chance(56, 0, None) == 56
    assert dec_mod.two_week_chance(56, 60, None) > 65
    assert dec_mod.two_week_chance(56, 100, 95) == 80
    assert dec_mod.two_week_chance(56, -100, 5) == 25


def test_decide_keeps_catalyst_setup_and_adds_hype_plus_horizons():
    d = _dossier(
        ape={"mentions": 80, "baseline": 8, "multiple": 10, "on_board": True,
             "communities": ["stocks", "options"], "change_24h_x": 3.0},
        st={"msgs_per_day": 40, "last_24h_vs_prior_daily": 3.0, "unique_authors": 30, "top5_author_share": 0.3,
            "bull_share_labelled": 0.8, "messages": 40},
        news={"articles": 9, "net_tone": 0.6},
        price={"ret_5d_pct": 3.0, "ret_20d_pct": 25.0, "above_50d_avg": True, "normal_week_pct": 6.0,
               "similar_126d_n": 80, "similar_126d_up_pct": 52, "similar_126d_p25_pct": -8.0, "similar_126d_p75_pct": 12.0,
               "similar_10d_n": 200, "similar_10d_up_pct": 58, "similar_10d_p25_pct": -3.0, "similar_10d_p75_pct": 5.0,
               "similar_10d_median_pct": 1.0,
               "similar_42d_n": 80, "similar_42d_up_pct": 55, "similar_42d_p25_pct": -8.0, "similar_42d_p75_pct": 12.0},
    )
    d.blocks["options"] = Block("o", True, {"unusual_premium_usd": 2_000_000, "unusual_call_premium_usd": 1_800_000})
    out = dec_mod.decide(d, {"near_term": {"direction": "up", "probability_pct": 65, "why": "talk spreading"},
                             "invalidation": "mentions fade"},
                         {"near_probability_pct": 65}, evidence=70)
    assert out.bias == "Up" and out.p_up >= 60
    assert out.action == "Setup" and out.setup == "Up / Setup" and out.display_setup == "Up / Setup (3/3)"
    assert out.usable_up is not None and out.conviction > 0
    assert out.hype_score > 0 and out.hype_verdict.startswith("Real hype")
    assert out.hype_short in ("Building", "Emerging", "Peaking", "Thin", "Pump", "Quiet", "Real")
    assert [h.sessions for h in out.horizons] == [10, 42, 126]
    assert out.horizon(10).p_up == out.p_up and out.platforms
    assert Hype(score=1).verdict == "No hype"
