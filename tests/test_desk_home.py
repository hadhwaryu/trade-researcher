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
                                   "volume_vs_20d_avg": 4.6, **price}),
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
