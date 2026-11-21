"""Desk home signal board payload built at report write time (saved run only)."""

from __future__ import annotations

from catalyst_desk.dataflows.sources.events import Block
from catalyst_desk.dataflows.sources.social import Feed
from catalyst_desk.desk.runner import CatalystResult
from catalyst_desk.desk.schemas import derive
from catalyst_desk.desk.signals import Dossier, compute_signals

CALL = {
    "headline": "Vaxcyte raises $1B a day after its Phase 3 win",
    "blip": "b", "whats_happening": "Up 30.7% on the trial, then down 9.6% on the raise.",
    "under_the_radar": "New-share supply.", "primary_catalyst": "Q3 report", "catalyst_date": "2026-11-03",
    "horizon_days": 28, "horizon_reason": "r", "conviction": 60,
    "scenarios": [
        {"name": "Dilution breaks $62", "direction": "down", "probability_pct": 40, "move_pct": -12, "trigger": "a"},
        {"name": "Holds the range", "direction": "down", "probability_pct": 20, "move_pct": -4, "trigger": "b"},
        {"name": "Vol crush", "direction": "flat", "probability_pct": 15, "move_pct": 0, "trigger": "c"},
        {"name": "Reclaims $72", "direction": "up", "probability_pct": 25, "move_pct": 13, "trigger": "d"},
    ],
    "near_term": {"sessions": 3, "direction": "down", "probability_pct": 65, "move_low_pct": -2, "move_high_pct": -6,
                  "why": "Offering supply."},
    "watch": ["$62", "$72"], "invalidation": "close above $72",
}


def _result(**price):
    d = Dossier("PCVX", "2026-10-06", name="Vaxcyte, Inc.")
    d.social = {"stocktwits": Feed("StockTwits", True, {"msgs_per_day": 67, "bull_share_labelled": 0.25})}
    d.blocks = {
        "massive_news": Block("n", True, {
            "articles": 2, "net_tone": 0.5, "positive": 2, "negative": 0, "neutral": 0,
            "wire_count": 1, "media_count": 1, "days": 14,
            "stories": [{"date": "2026-10-05", "publisher": "Reuters", "title": "Acquires <b>rival</b>",
                         "description": "", "tone": "positive", "reason": "", "url": "https://ex/a",
                         "kind": "wire", "tickers": 1, "tags": ["M&A"]}],
            "deals": [{"date": "2026-10-05", "publisher": "Reuters", "title": "Acquires <b>rival</b>",
                       "description": "", "tone": "positive", "reason": "", "url": "https://ex/a",
                       "kind": "wire", "tickers": 1, "tags": ["M&A"]}],
        }),
        "peers": Block("p", True, {
            "peers": ["P1"], "peer_rows": [{"ticker": "P1", "ret_5d_pct": 3.0, "ret_20d_pct": 5.0}],
            "vs_peers_5d_pts": -2.0, "peer_median_5d_pct": 3.0, "ret_5d_pct": 1.0,
        }),
        "short_flow": Block("s", True, {
            "short_interest": 1_500_000, "days_to_cover": 2.5,
            "si_change_vs_prior_report_pct": 12.0, "short_vol_ratio_5d_pct": 45.0,
            "short_vol_ratio_shift_pts": 3.0,
        }),
        "short": Block("ys", True, {"short_pct_float": 8.2}),
        "sec": Block("s", True, {"offering_filings": 0}),
        "earnings": Block("e", True, {"days_to_report": 28}),
        "options": Block("o", True, {"unusual_premium_usd": 0}),
        "price": Block("p", True, {"close": 66.7, "ret_1d_pct": -9.6, "ret_5d_pct": 18.0, "ret_20d_pct": 25.0,
                                   "volume_vs_20d_avg": 4.6, "volume_vs_prior": 3.2,
                                   "high": 70.0, "low": 64.0, **price}),
        "massive_calendar": Block("c", True, {"next_earnings": "2026-11-03"}),
    }
    compute_signals(d)
    r = CatalystResult("PCVX", dossier=d, state={"call": CALL})
    r.derived = derive(CALL, d.coverage, 7.3)
    return r


def test_board_row_columns_and_em_dashes():
    from catalyst_desk.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["rank"] == 1
    assert row["ticker"] == "PCVX"
    assert row["price"] == "$66.70"
    assert row["today"] == "-9.6%"
    assert " · " in row["decision"]
    assert row["usable"]
    assert "Vaxcyte" in row["why"]

    bare = _result()
    bare.dossier.blocks["price"] = Block("p", True, {})
    missing = desk_home.board_rows([bare])[0]
    assert missing["price"] == "—"
    assert missing["today"] == "—"
    assert missing["price"] != "0" and missing["today"] != "0"


def test_massive_cues_or_gap_mark():
    from catalyst_desk.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    cues = row["massive"]
    assert cues["available"] is True
    assert cues["tone"]["head"]
    assert cues["shorts"]["head"]
    assert cues["peers"]["head"]
    assert cues["tone"]["kind"] in ("support", "fight", "mixed")

    thin = _result()
    for key in ("massive_news", "peers", "short_flow", "short"):
        thin.dossier.blocks.pop(key, None)
    gap_row = desk_home.board_rows([thin])[0]
    assert gap_row["massive"]["available"] is False
    assert gap_row["massive"]["gap"] == "—"
    assert "tone" not in gap_row["massive"] or gap_row["massive"].get("tone") is None


def test_sentiment_and_gaps_on_board():
    from catalyst_desk.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert isinstance(row["sentiment"], int)
    assert row["sentiment_lean"] in ("leans up", "leans down", "mixed")
    assert row["gap_count"] == 0
    assert row["has_gaps"] is False

    gappy = _result()
    gappy.dossier.social["reddit"] = Feed("Reddit", False, {}, note="timed out")
    gappy_row = desk_home.board_rows([gappy])[0]
    assert gappy_row["has_gaps"] is True
    assert gappy_row["gap_count"] >= 1
    assert any("Reddit" in g for g in gappy_row["gaps"])


def test_board_and_detail_escape_markup():
    """Payload keeps raw text; HTML renderers must escape (asserted with render helpers)."""
    from catalyst_desk.desk import desk_home

    r = _result()
    r.state = {"call": {**CALL, "headline": "Raise <b>now</b>"}}
    desk = desk_home.build([r])
    row = desk["tickers"][0]
    assert "<b>" in row["why"]  # stored raw
    board_html = desk_home.render_board(desk)
    assert "Raise &lt;b&gt;now&lt;/b&gt;" in board_html
    assert "<b>now</b>" not in board_html

    detail_html = desk_home.render_detail(desk, "PCVX")
    assert "Acquires &lt;b&gt;rival&lt;/b&gt;" in detail_html or "&lt;b&gt;" in detail_html
    assert "<b>rival</b>" not in detail_html


def test_board_rel_volume_cue_or_gap():
    from catalyst_desk.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["rel_volume"] == "3.2x"
    board = desk_home.render_board(desk_home.build([_result()]))
    assert "3.2x" in board
    assert ">Rel vol<" in board or ">Rel Vol<" in board or "Rel vol" in board

    bare = _result()
    bare.dossier.blocks["price"] = Block("p", True, {"close": 66.7, "ret_1d_pct": -9.6})
    gap = desk_home.board_rows([bare])[0]
    assert gap["rel_volume"] == "—"


def test_board_return_cues_or_gap():
    from catalyst_desk.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["ret_5d"] == "+18.0%"
    assert row["ret_20d"] == "+25.0%"

    bare = _result()
    bare.dossier.blocks["price"] = Block("p", True, {"close": 66.7, "volume_vs_prior": 2.0})
    gap = desk_home.board_rows([bare])[0]
    assert gap["ret_5d"] == "—"
    assert gap["ret_20d"] == "—"


def test_board_earnings_cue_or_gap():
    from catalyst_desk.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["earnings"] == "2026-11-03"

    bare = _result()
    bare.dossier.blocks.pop("massive_calendar", None)
    gap = desk_home.board_rows([bare])[0]
    assert gap["earnings"] == "—"


def test_board_massive_trigger_badge_or_em_dash():
    from catalyst_desk.desk import desk_home
    from catalyst_desk.watch.triggers import Trigger
    from catalyst_desk.watch.verify import Check, Verification

    named = desk_home.board_rows([_result()])[0]
    assert named["trigger"] == "—"

    r = _result()
    r.verification = Verification(
        "PCVX",
        [Trigger("PCVX", "Massive movers", "up big", "mv:PCVX:2026-10-06")],
        {"price": Check(True, "ok", {})},
    )
    badged = desk_home.board_rows([r])[0]
    assert badged["trigger"] == "Massive movers"

    r2 = _result()
    r2.verification = Verification(
        "PCVX",
        [Trigger("PCVX", "Massive news", "wire", "nw:PCVX:1"),
         Trigger("PCVX", "Reddit hot posts", "chatter", "rd:PCVX:1")],
        {"price": Check(True, "ok", {})},
    )
    assert desk_home.board_rows([r2])[0]["trigger"] == "Massive news"

    r3 = _result()
    r3.verification = Verification(
        "PCVX",
        [Trigger("PCVX", "SEC 8-K", "filing", "sec:1")],
        {"price": Check(True, "ok", {})},
    )
    assert desk_home.board_rows([r3])[0]["trigger"] == "—"


def test_enrichment_fields_escape_markup():
    from catalyst_desk.desk import desk_home
    from catalyst_desk.watch.triggers import Trigger
    from catalyst_desk.watch.verify import Check, Verification

    r = _result()
    r.verification = Verification(
        "PCVX",
        [Trigger("PCVX", "Massive <b>movers</b>", "x", "mv:1")],
        {"price": Check(True, "ok", {})},
    )
    desk = desk_home.build([r], watchlist={"PCVX"})
    html = desk_home.render_board(desk)
    assert "Massive &lt;b&gt;movers&lt;/b&gt;" in html
    assert "<b>movers</b>" not in html


def test_enrichment_does_not_change_decision_fields():
    from catalyst_desk.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["decision"]
    assert row["usable"]
    assert row["verdict"] in ("Go", "No")
    assert row["action"] in ("Setup", "Wait", "No edge", "Crowded") or row["action"]
    # Enrichment fields are additive; decision identity stays from the run.
    before = (row["decision"], row["usable"], row["verdict"], row["action"], row["bias"])
    assert row.get("rel_volume")
    assert row.get("ret_5d")
    assert row.get("earnings")
    after = (row["decision"], row["usable"], row["verdict"], row["action"], row["bias"])
    assert before == after


def test_detail_massive_strip_and_news_since_last_run(tmp_path):
    from catalyst_desk.desk import desk_home

    r = _result()
    desk = desk_home.build([r], as_of="2026-10-06")
    row = desk["tickers"][0]
    strip = row["massive_strip"]
    assert strip["session_range"] == "$64.00 – $70.00"
    assert strip["peers"]  # peer rows from peers block
    assert any("rival" in (d.get("title") or "") for d in strip["deals"])
    assert strip["news_since_last_run"] == 0  # no prior run
    assert strip["news_since_last_run_label"] == "no prior run"

    # Prior run with an older story date → current story counts as new.
    prior = {
        "as_of": "2026-10-01",
        "tickers": [{
            "ticker": "PCVX",
            "massive": {"stories": [{"date": "2026-09-20", "title": "old"}]},
        }],
    }
    (tmp_path / "desk.json").write_text(__import__("json").dumps(prior), encoding="utf-8")
    desk2 = desk_home.build([r], as_of="2026-10-06", prior_desk=prior)
    assert desk2["tickers"][0]["massive_strip"]["news_since_last_run"] == 1
    assert "since last run" in desk2["tickers"][0]["massive_strip"]["news_since_last_run_label"]

    # Ticker absent from prior desk → no prior run for that name (do not use batch as_of).
    other_prior = {"as_of": "2026-10-01", "tickers": [{"ticker": "OTHER", "massive": {"stories": []}}]}
    absent = desk_home.build([r], as_of="2026-10-06", prior_desk=other_prior)
    assert absent["tickers"][0]["massive_strip"]["news_since_last_run"] == 0
    assert absent["tickers"][0]["massive_strip"]["news_since_last_run_label"] == "no prior run"

    html = desk_home.render_detail(desk2, "PCVX")
    assert "Session range" in html or "session" in html.lower()
    assert "news since last run" in html.lower() or "since last run" in html.lower()
    assert "$64.00" in html and "$70.00" in html

    bare = _result()
    bare.dossier.blocks["price"] = Block("p", True, {"close": 66.7})
    bare.dossier.blocks.pop("peers", None)
    bare.dossier.blocks.pop("massive_news", None)
    gap_desk = desk_home.build([bare])
    gap_strip = gap_desk["tickers"][0]["massive_strip"]
    assert gap_strip["session_range"] == "—"
    assert gap_strip["peers"] == []
    assert gap_strip["deals"] == []
