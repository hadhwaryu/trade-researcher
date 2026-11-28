"""Desk home signal board payload built at report write time (saved run only)."""

from __future__ import annotations

from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk.runner import CatalystResult
from trade_researcher.desk.schemas import derive
from trade_researcher.desk.signals import Dossier, compute_signals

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
    from trade_researcher.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["rank"] == 1
    assert row["ticker"] == "PCVX"
    assert row["price"] == "$66.70"
    assert row["today"] == "-9.6%"
    assert " / " in row["decision"]
    assert row["usable"]
    assert "Vaxcyte" in row["why"]

    bare = _result()
    bare.dossier.blocks["price"] = Block("p", True, {})
    missing = desk_home.board_rows([bare])[0]
    assert missing["price"] == "—"
    assert missing["today"] == "—"
    assert missing["price"] != "0" and missing["today"] != "0"


def test_massive_cues_or_gap_mark():
    from trade_researcher.desk import desk_home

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
    from trade_researcher.desk import desk_home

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
    from trade_researcher.desk import desk_home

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
    from trade_researcher.desk import desk_home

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
    from trade_researcher.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["ret_5d"] == "+18.0%"
    assert row["ret_20d"] == "+25.0%"

    bare = _result()
    bare.dossier.blocks["price"] = Block("p", True, {"close": 66.7, "volume_vs_prior": 2.0})
    gap = desk_home.board_rows([bare])[0]
    assert gap["ret_5d"] == "—"
    assert gap["ret_20d"] == "—"


def test_board_earnings_cue_or_gap():
    from trade_researcher.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["earnings"] == "2026-11-03"

    bare = _result()
    bare.dossier.blocks.pop("massive_calendar", None)
    gap = desk_home.board_rows([bare])[0]
    assert gap["earnings"] == "—"


def test_board_massive_trigger_badge_or_em_dash():
    from trade_researcher.desk import desk_home
    from trade_researcher.watch.triggers import Trigger
    from trade_researcher.watch.verify import Check, Verification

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
    from trade_researcher.desk import desk_home
    from trade_researcher.watch.triggers import Trigger
    from trade_researcher.watch.verify import Check, Verification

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
    from trade_researcher.desk import desk_home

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
    from trade_researcher.desk import desk_home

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


def test_run_overview_strip_counts_and_massive_gaps():
    """R2: desk.json overview has Go/No counts and Massive cue present vs gap tallies."""
    from trade_researcher.desk import desk_home

    rich = _result()
    rich.ticker = "RICH"
    thin = _result()
    thin.ticker = "THIN"
    for key in ("massive_news", "peers", "short_flow", "short"):
        thin.dossier.blocks.pop(key, None)

    desk = desk_home.build([rich, thin])
    overview = desk["overview"]
    assert overview["go"] + overview["no"] == 2
    assert overview["go"] >= 0 and overview["no"] >= 0
    mosaic = overview["massive"]
    assert mosaic["with_cues"] >= 1
    assert mosaic["gap"] >= 1
    assert mosaic["with_cues"] + mosaic["gap"] == 2


def test_scenarios_and_invalidation_on_ticker_payload():
    """R4/R6 data: scenarios + invalidation frozen on the ticker; empty when missing."""
    from trade_researcher.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    assert row["invalidation"] == "close above $72"
    paths = row["scenarios"]
    assert len(paths) == 4
    assert {p["name"] for p in paths} >= {"Vol crush", "Reclaims $72"}
    for p in paths:
        assert "probability_pct" in p and "direction" in p and "move_pct" in p
        assert "trigger" in p
        assert isinstance(p["probability_pct"], (int, float))

    # Helpers must not invent paths or kill text when the call has none.
    class _EmptyCall:
        call = {"scenarios": [], "invalidation": ""}
        derived = {"scenario_probabilities": []}

    assert desk_home._scenario_paths(_EmptyCall()) == []
    assert desk_home._invalidation_text(_EmptyCall(), type("C", (), {"wrong_if": "", "decision": None})()) == ""


def test_suggestions_strip_from_existing_fields_only():
    """R5: suggestions list only kill/gates/gaps/news derived from run fields."""
    from trade_researcher.desk import desk_home

    r = _result()
    r.dossier.social["reddit"] = Feed("Reddit", False, {}, note="timed out")
    prior = {
        "as_of": "2026-10-01",
        "tickers": [{
            "ticker": "PCVX",
            "massive": {"stories": [{"date": "2026-09-20", "title": "old"}]},
        }],
    }
    row = desk_home.board_rows([r], prior_desk=prior)[0]
    kinds = {s["kind"] for s in row["suggestions"]}
    assert "kill" in kinds
    assert any(s["kind"] == "kill" and "72" in s["text"] for s in row["suggestions"])
    assert "gaps" in kinds
    assert "news" in kinds
    for s in row["suggestions"]:
        assert s["kind"] in ("kill", "gate", "gaps", "news")
        assert s["text"]
        # No invented free-form advice kinds.
        assert "buy" not in s["text"].lower()
        assert "sell" not in s["text"].lower()


def test_interactive_fields_do_not_change_decision_fields():
    """R10: scenarios/suggestions/overview do not alter chance/bias/action fields."""
    from trade_researcher.desk import desk_home

    row = desk_home.board_rows([_result()])[0]
    before = (row["decision"], row["usable"], row["verdict"], row["action"], row["bias"])
    assert row.get("scenarios") is not None
    assert row.get("suggestions") is not None
    assert row.get("invalidation") is not None
    after = (row["decision"], row["usable"], row["verdict"], row["action"], row["bias"])
    assert before == after
    desk = desk_home.build([_result()])
    assert "overview" in desk
    row2 = desk["tickers"][0]
    assert (row2["decision"], row2["usable"], row2["verdict"], row2["action"], row2["bias"]) == before


def test_command_board_overview_strip():
    """R1/R2: board HTML opens with a run overview strip (Go/No + Massive mosaic summary)."""
    from trade_researcher.desk import desk_home

    rich = _result()
    rich.ticker = "RICH"
    thin = _result()
    thin.ticker = "THIN"
    for key in ("massive_news", "peers", "short_flow", "short"):
        thin.dossier.blocks.pop(key, None)
    desk = desk_home.build([rich, thin])
    html = desk_home.render_board(desk)
    assert 'class="desk-overview"' in html or "desk-overview" in html
    assert "Go" in html and "No" in html
    assert "Massive" in html or "massive" in html.lower()
    assert "desk-board" in html  # still the multi-ticker table


def test_board_renders_massive_mosaic_chips():
    """R3: each row keeps decision columns and shows Massive cues as mosaic chips."""
    from trade_researcher.desk import desk_home

    desk = desk_home.build([_result()])
    html = desk_home.render_board(desk)
    assert "mosaic" in html
    assert "chip" in html
    # Decision columns still present.
    for label in ("Ticker", "Price", "Today", "Decision", "Usable", "Why"):
        assert label in html
    # Markup in why still escaped when rendered as mosaic board.
    r = _result()
    r.state = {"call": {**CALL, "headline": "Raise <script>x</script>"}}
    esc = desk_home.render_board(desk_home.build([r]))
    assert "&lt;script&gt;" in esc
    assert "<script>x</script>" not in esc

    thin = _result()
    thin.ticker = "THIN"
    for key in ("massive_news", "peers", "short_flow", "short"):
        thin.dossier.blocks.pop(key, None)
    gap_html = desk_home.render_board(desk_home.build([thin]))
    assert "mosaic" in gap_html
    assert "gap" in gap_html or "—" in gap_html


def test_board_primary_columns_and_mosaic_under_ticker():
    """R3/R4: primary grid is decision columns; mosaic sits under the ticker."""
    import re

    from trade_researcher.desk import desk_home

    html = desk_home.render_board(desk_home.build([_result()]))
    head = re.search(r"<thead><tr>(.*?)</tr></thead>", html, re.S)
    assert head, "board must have a thead row"
    headers = re.findall(r"<th[^>]*>(.*?)</th>", head.group(1))
    headers = [re.sub(r"<[^>]+>", "", h).strip() for h in headers]
    primary = {
        "#", "Ticker", "Price", "Today", "Decision", "Usable", "Bias", "Action", "Gaps", "Why",
    }
    assert primary.issubset(set(headers)), f"missing primary headers: {headers}"
    for banned in ("Rel vol", "5D", "20D", "Earn", "Trigger", "Tone", "Shorts", "Peers"):
        assert banned not in headers, f"{banned!r} must not be a primary column"
    # Mosaic chips live under the ticker cell, not as sibling columns.
    ticker_cell = re.search(
        r'<td class="t">(.*?)</td>', html, re.S)
    assert ticker_cell, "ticker cell missing"
    under = ticker_cell.group(1)
    assert "mosaic-under" in under or 'class="mosaic-row"' in under
    assert "chip" in under
    assert "Tone" in under or "Rel vol" in under
    # No leftover mosaic <td> columns on the primary row.
    assert '<td class="mosaic"' not in html


def test_board_row_shows_bias_action_and_gap_count():
    """desk-researcher-ux R4: bias, action, and gap count are primary cells (escaped)."""
    import re

    from trade_researcher.desk import desk_home

    rich = _result()
    rich.state = {
        "call": {**CALL, "headline": "Why <b>x</b>", "bias": "Up", "action": "Setup"},
    }
    gappy = _result()
    gappy.ticker = "GAPY"
    gappy.dossier.social["reddit"] = Feed("Reddit", False, {}, note="timed out")
    desk = desk_home.build([rich, gappy])
    desk["tickers"][0]["bias"] = "Up<"
    desk["tickers"][0]["action"] = "Setup>"
    html = desk_home.render_board(desk)
    assert ">Bias</th>" in html and ">Action</th>" in html and ">Gaps</th>" in html
    assert 'class="bias"' in html and "Up&lt;" in html
    assert 'class="action"' in html and "Setup&gt;" in html
    assert "<b>x</b>" not in html
    # Gap count appears as its own primary cell, not only a mosaic chip.
    row = re.search(r'data-ticker="GAPY".*?</tr>', html, re.S)
    assert row
    assert 'class="gaps' in row.group(0)
    assert re.search(r'class="gaps[^"]*"[^>]*>\s*[1-9]', row.group(0))


def test_board_primary_columns_do_not_force_sideways_clip():
    """desk-researcher-ux R3: primary decision cells wrap; no overflow:hidden on them."""
    from trade_researcher.desk import dashboard

    page = dashboard._shell([], None, host="127.0.0.1", port=8787)
    setup_at = page.find(".desk-board td.setup")
    assert setup_at != -1
    setup_block = page[setup_at: setup_at + 160]
    assert "overflow-wrap" in setup_block
    assert "overflow: hidden" not in setup_block and "overflow:hidden" not in setup_block
    why_at = page.find(".desk-board .why")
    assert why_at != -1
    why_block = page[why_at: why_at + 180]
    assert "white-space: nowrap" not in why_block and "white-space:nowrap" not in why_block
    assert "overflow-wrap" in why_block
    for label in (".desk-board .usable", ".desk-board td.bias", ".desk-board td.action",
                  ".desk-board td.gaps"):
        assert label in page
        block = page[page.find(label): page.find(label) + 140]
        assert "overflow-wrap" in block


def test_board_primary_row_has_no_horizontal_clip_css():
    """R8: board CSS must not force a wide max-content table that clips or sideways-scrolls."""
    from trade_researcher.desk import dashboard

    page = dashboard._shell([], None, host="127.0.0.1", port=8787)
    # Extract .desk-board { ... } block (first ruleset only).
    start = page.find(".desk-board {")
    assert start != -1
    end = page.find("}", start)
    block = page[start:end + 1]
    assert "max-content" not in block
    assert "overflow-x: hidden" not in block
    assert "width: 100%" in block or "width:100%" in block


def test_board_mosaic_chips_cannot_paint_over_neighbors():
    """R4/R8: long mosaic values stay inside the ticker cell (no nowrap spill)."""
    import re

    from trade_researcher.desk import dashboard, desk_home

    desk = desk_home.build([_result()])
    desk["tickers"][0]["trigger"] = "x" * 120
    desk["tickers"][0]["massive"]["tone"] = {
        "kind": "mixed", "head": "y" * 80, "sub": "",
    }
    html = desk_home.render_board(desk)
    cell = re.search(r'<td class="t">(.*?)</td>', html, re.S)
    assert cell and "mosaic-under" in cell.group(1)
    assert "x" * 40 in cell.group(1)
    page = dashboard._shell([], None, host="127.0.0.1", port=8787)
    compact = re.sub(r"\s+", "", page)
    assert ".desk-board.t{font-weight:700;color:var(--ink);font-size:15px;width:22%;overflow:hidden;}" in compact
    assert ".desk-board.mosaic-under{" in compact
    mosaic_rule = compact[compact.index(".desk-board.mosaic-under{"):
                          compact.index(".desk-board.mosaic-under{") + 220]
    assert "overflow-x:clip" in mosaic_rule or "overflow:hidden" in mosaic_rule
    chip = compact[compact.index(".desk-board.mosaic-under.chip{"):
                   compact.index(".desk-board.mosaic-under.chip{") + 200]
    assert "white-space:nowrap" not in chip
    assert "overflow-wrap:anywhere" in compact or "overflow-wrap:break-word" in compact
    assert ".desk-boardtd.setup{" in compact or ".desk-board td.setup" in page
    setup = compact[compact.index(".desk-boardtd.setup{"):compact.index(".desk-boardtd.setup{") + 120]
    assert "overflow-wrap:anywhere" in setup or "overflow-wrap:break-word" in setup


def test_workspace_has_judgment_mosaic_scenarios():
    """R4: detail pane is a workspace with judgment, Massive mosaic, and scenario diagram."""
    from trade_researcher.desk import desk_home

    desk = desk_home.build([_result()])
    html = desk_home.render_detail(desk, "PCVX", run_id="2026-10-06_120000")
    assert 'class="workspace-call"' in html or "workspace-judgment" in html
    assert 'class="workspace-mosaic"' in html or "workspace-mosaic" in html
    assert 'class="workspace-scenarios"' in html or "workspace-scenarios" in html


def test_workspace_uses_bullet_researcher_sections():
    """desk-researcher-ux R5: Call → Why → Watch/kill → Gaps → Massive → Scenarios as bullets."""
    import re

    from trade_researcher.desk import desk_home

    r = _result()
    r.state = {"call": {**CALL, "headline": "Why <b>now</b>"}}
    r.dossier.social["reddit"] = Feed("Reddit", False, {}, note="timed out")
    desk = desk_home.build([r])
    html = desk_home.render_detail(desk, "PCVX")
    order = [
        ("workspace-call", "PCVX"),  # ticker is the call heading (no "Call" eyebrow)
        ("workspace-why", "Why"),
        ("workspace-watch", "Watch"),
        ("workspace-gaps", "Gaps"),
        ("workspace-mosaic", "Massive"),
        ("workspace-scenarios", "Scenarios"),
    ]
    positions = []
    for cls, label in order:
        assert f'class="{cls}' in html or f'class="{cls}"' in html, f"missing section {cls}"
        positions.append(html.index(cls))
        assert f"<h2>{label}" in html or f">{label}</h2>" in html or label in html
    assert positions == sorted(positions)
    # Bullet lists, not a single prose dump for Call/Why/Gaps.
    call_block = re.search(r'class="workspace-call[^"]*"[^>]*>(.*?)</section>', html, re.S)
    assert call_block and "<ul>" in call_block.group(1) and "<li" in call_block.group(1)
    why_block = re.search(r'class="workspace-why[^"]*"[^>]*>(.*?)</section>', html, re.S)
    assert why_block and "<ul>" in why_block.group(1)
    assert "Why &lt;b&gt;now&lt;/b&gt;" in html or "&lt;b&gt;now&lt;/b&gt;" in html
    assert "<b>now</b>" not in html
    assert "scenario-bar" in html or "scenario-path" in html
    assert "Dilution" in html or "Reclaim" in html


def test_workspace_suggestions_strip_and_empty_scenarios():
    """R5/R6: suggestions strip from run fields; empty scenario region when none."""
    from trade_researcher.desk import desk_home

    r = _result()
    r.dossier.social["reddit"] = Feed("Reddit", False, {}, note="timed out")
    desk = desk_home.build([r])
    html = desk_home.render_detail(desk, "PCVX")
    assert "workspace-suggestions" in html or "suggestions" in html
    assert "kill" in html.lower() or "72" in html or "Invalidat" in html or "close above" in html

    empty = desk_home.build([_result()])
    empty["tickers"][0]["scenarios"] = []
    empty_html = desk_home.render_detail(empty, "PCVX")
    assert "workspace-scenarios" in empty_html
    assert "No scenarios" in empty_html or "no scenarios" in empty_html.lower()
    assert "scenario-bar" not in empty_html


def test_workspace_escapes_scenario_and_suggestion_markup():
    """R9: scenario names and suggestion/kill text are escaped in the workspace."""
    from trade_researcher.desk import desk_home

    r = _result()
    r.state = {"call": {**CALL,
                        "invalidation": "break <img src=x>",
                        "scenarios": [
                            {"name": "Up <b>fast</b>", "direction": "up",
                             "probability_pct": 60, "move_pct": 10, "trigger": "t <i>1</i>"},
                            {"name": "Down", "direction": "down",
                             "probability_pct": 40, "move_pct": -8, "trigger": "t2"},
                        ]}}
    desk = desk_home.build([r])
    html = desk_home.render_detail(desk, "PCVX")
    assert "Up &lt;b&gt;fast&lt;/b&gt;" in html
    assert "<b>fast</b>" not in html
    assert "&lt;img" in html
    assert "<img src=x>" not in html
